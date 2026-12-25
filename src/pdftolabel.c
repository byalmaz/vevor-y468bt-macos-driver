/*
 * pdftolabel — préfiltre CUPS (PDF vers PDF) du pilote VEVOR Y468BT.
 *
 * Quand la fenêtre d'impression de macOS garde le format d'une autre imprimante (A4, Letter),
 * l'application met la page en forme pour ce format et CUPS ne garde que le coin qui tient sur
 * l'étiquette. Ce préfiltre repère les pages plus grandes que l'étiquette, retire leurs marges
 * blanches et ajuste leur contenu à l'étiquette, sans le rendre plus grand que dans le document.
 * Une page en paysage (6 x 4 po, par exemple) est tournée au lieu d'être rognée.
 *
 * Un document dont toutes les pages tiennent sur l'étiquette en portrait (à 5 % près, pour qu'une
 * page 4 x 6 po exacte reste comme avant) est transmis tel quel, octet pour octet.
 *
 * Usage (appelé par CUPS) : pdftolabel job user title copies options [file]
 */

#include <CoreGraphics/CoreGraphics.h>
#include <cups/cups.h>
#include <cups/ppd.h>
#include <errno.h>
#include <fcntl.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#define MM              (72.0 / 25.4)
#define FIT_TOLERANCE   1.05            /* une page jusqu'à 5 % plus grande que l'étiquette tient */
#define MARGIN          (2.0 * MM)      /* marge laissée autour du contenu */
#define RENDER_SCALE    2.0             /* rendu à 144 dpi pour repérer le contenu */
#define INK_MAX         230             /* gris <= 230 : du contenu ; au-delà : blanc */
#define ROTATE_GAIN     1.02            /* tourner seulement si le contenu y gagne au moins 2 % */
#define MAX_PAGE_POINTS (200.0 * 72.0)  /* pages plus grandes : laissées telles quelles */

typedef struct
{
  double width, height;                 /* étiquette, en points */
  int    enabled;
} target_t;

static CFMutableDataRef
read_input(int fd)
{
  CFMutableDataRef data = CFDataCreateMutable(kCFAllocatorDefault, 0);
  unsigned char    buffer[65536];
  ssize_t          bytes;

  while ((bytes = read(fd, buffer, sizeof(buffer))) != 0)
  {
    if (bytes < 0)
    {
      if (errno == EINTR)
        continue;
      CFRelease(data);
      return (NULL);
    }
    CFDataAppendBytes(data, buffer, bytes);
  }

  return (data);
}

static int
write_all(const unsigned char *bytes, size_t length)
{
  while (length > 0)
  {
    ssize_t written = write(1, bytes, length);

    if (written < 0)
    {
      if (errno == EINTR)
        continue;
      return (-1);
    }
    bytes  += written;
    length -= (size_t)written;
  }

  return (0);
}

/* Taille de l'étiquette choisie pour la tâche et réglage de l'option FitOversize. */
static void
load_target(const char *argv5, target_t *t)
{
  int           num_options;
  cups_option_t *options = NULL;
  ppd_file_t    *ppd;
  const char    *value = NULL;

  t->width   = 283.0;                   /* 4 x 6 po, mêmes dimensions que le PPD */
  t->height  = 425.0;
  t->enabled = 1;

  num_options = cupsParseOptions(argv5, 0, &options);

  if ((ppd = ppdOpenFile(getenv("PPD"))) != NULL)
  {
    ppd_size_t   *size;
    ppd_choice_t *choice;

    ppdMarkDefaults(ppd);
    cupsMarkOptions(ppd, num_options, options);

    if ((size = ppdPageSize(ppd, NULL)) != NULL && size->width > 0 && size->length > 0)
    {
      t->width  = size->width;
      t->height = size->length;
    }

    if ((choice = ppdFindMarkedChoice(ppd, "FitOversize")) != NULL)
      value = choice->choice;
  }

  if (!value)
    value = cupsGetOption("FitOversize", num_options, options);

  if (value && !strcmp(value, "Crop"))
    t->enabled = 0;

  if (ppd)
    ppdClose(ppd);
  cupsFreeOptions(num_options, options);
}

/* Taille de la page telle qu'elle s'affiche (rotation de la page comprise). */
static CGSize
page_size(CGPDFPageRef page)
{
  CGRect box = CGPDFPageGetBoxRect(page, kCGPDFCropBox);
  int    angle = ((CGPDFPageGetRotationAngle(page) % 360) + 360) % 360;

  if (angle == 90 || angle == 270)
    return (CGSizeMake(box.size.height, box.size.width));

  return (box.size);
}

/* Place la page dans le rectangle (0, 0, largeur, hauteur), rotation de la page comprise. */
static CGAffineTransform
page_transform(CGPDFPageRef page, CGSize size)
{
  return (CGPDFPageGetDrawingTransform(page, kCGPDFCropBox, CGRectMake(0, 0, size.width, size.height), 0, true));
}

static int
fits(CGSize page, const target_t *t)
{
  return (page.width <= t->width * FIT_TOLERANCE + 1.0 && page.height <= t->height * FIT_TOLERANCE + 1.0);
}

/* Rectangle qui contient tout ce qui sera imprimé sur la page ; vide si la page est blanche. */
static CGRect
content_box(CGPDFPageRef page, CGSize size)
{
  size_t          width = (size_t)ceil(size.width * RENDER_SCALE), height = (size_t)ceil(size.height * RENDER_SCALE);
  CGColorSpaceRef gray = CGColorSpaceCreateDeviceGray();
  CGContextRef    context = CGBitmapContextCreate(NULL, width, height, 8, 0, gray, (CGBitmapInfo)kCGImageAlphaNone);
  const unsigned char *pixels;
  size_t          row_bytes, x, y, min_x = width, max_x = 0, min_y = height, max_y = 0;
  CGRect          box = CGRectNull;

  CGColorSpaceRelease(gray);
  if (!context)
    return (CGRectNull);

  CGContextSetGrayFillColor(context, 1.0, 1.0);
  CGContextFillRect(context, CGRectMake(0, 0, width, height));
  CGContextScaleCTM(context, RENDER_SCALE, RENDER_SCALE);
  CGContextConcatCTM(context, page_transform(page, size));
  CGContextClipToRect(context, CGPDFPageGetBoxRect(page, kCGPDFCropBox));
  CGContextDrawPDFPage(context, page);

  pixels    = CGBitmapContextGetData(context);
  row_bytes = CGBitmapContextGetBytesPerRow(context);

  for (y = 0; y < height; y ++)
  {
    const unsigned char *row = pixels + y * row_bytes;

    for (x = 0; x < width; x ++)
      if (row[x] <= INK_MAX)
      {
        if (x < min_x) min_x = x;
        if (x > max_x) max_x = x;
        if (y < min_y) min_y = y;
        if (y > max_y) max_y = y;
      }
  }

  /* La première ligne de la mémoire est le haut de l'image. */
  if (min_x <= max_x)
    box = CGRectMake(min_x / RENDER_SCALE, (height - 1 - max_y) / RENDER_SCALE,
                     (max_x - min_x + 1) / RENDER_SCALE, (max_y - min_y + 1) / RENDER_SCALE);

  CGContextRelease(context);
  return (box);
}

static void
begin_page(CGContextRef pdf, double width, double height)
{
  CGRect            media = CGRectMake(0, 0, width, height);
  CFDataRef         box = CFDataCreate(kCFAllocatorDefault, (const UInt8 *)&media, sizeof(media));
  const void        *keys[] = { kCGPDFContextMediaBox };
  const void        *values[] = { box };
  CFDictionaryRef   info = CFDictionaryCreate(kCFAllocatorDefault, keys, values, 1, &kCFTypeDictionaryKeyCallBacks,
                                              &kCFTypeDictionaryValueCallBacks);

  CGPDFContextBeginPage(pdf, info);
  CFRelease(info);
  CFRelease(box);
}

/* Dessine le contenu de la page, ajusté à l'étiquette. */
static void
draw_fitted(CGContextRef pdf, CGPDFPageRef page, CGSize size, const target_t *t, int number)
{
  CGRect box = content_box(page, size);
  double scale, rotated_scale;
  int    rotate;

  begin_page(pdf, t->width, t->height);

  if (CGRectIsNull(box))
  {
    fprintf(stderr, "DEBUG: Page %d vide.\n", number);
    CGPDFContextEndPage(pdf);
    return;
  }

  /* Jamais plus grand que dans le document ; tourner seulement si le contenu y gagne vraiment. */
  box           = CGRectInset(box, -MARGIN, -MARGIN);
  scale         = fmin(1.0, fmin(t->width / box.size.width, t->height / box.size.height));
  rotated_scale = fmin(1.0, fmin(t->width / box.size.height, t->height / box.size.width));
  rotate        = rotated_scale > scale * ROTATE_GAIN;

  if (rotate)
    scale = rotated_scale;

  fprintf(stderr, "DEBUG: Page %d de %.0f x %.0f mm : contenu de %.0f x %.0f mm ajusté à l'étiquette (%.0f %%%s).\n",
          number, size.width / MM, size.height / MM, box.size.width / MM, box.size.height / MM, scale * 100.0,
          rotate ? ", tourné de 90°" : "");

  CGContextSaveGState(pdf);
  CGContextTranslateCTM(pdf, t->width / 2.0, t->height / 2.0);
  if (rotate)
    CGContextRotateCTM(pdf, M_PI_2);
  CGContextScaleCTM(pdf, scale, scale);
  CGContextTranslateCTM(pdf, -CGRectGetMidX(box), -CGRectGetMidY(box));
  CGContextClipToRect(pdf, box);
  CGContextConcatCTM(pdf, page_transform(page, size));
  CGContextClipToRect(pdf, CGPDFPageGetBoxRect(page, kCGPDFCropBox));
  CGContextDrawPDFPage(pdf, page);
  CGContextRestoreGState(pdf);

  CGPDFContextEndPage(pdf);
}

/* Recopie une page qui tient déjà sur l'étiquette, sans la modifier. */
static void
draw_unchanged(CGContextRef pdf, CGPDFPageRef page, CGSize size)
{
  begin_page(pdf, size.width, size.height);
  CGContextSaveGState(pdf);
  CGContextConcatCTM(pdf, page_transform(page, size));
  CGContextClipToRect(pdf, CGPDFPageGetBoxRect(page, kCGPDFCropBox));
  CGContextDrawPDFPage(pdf, page);
  CGContextRestoreGState(pdf);
  CGPDFContextEndPage(pdf);
}

int
main(int argc, char *argv[])
{
  int                fd = 0, status = 0;
  size_t             pages, i, oversized = 0;
  target_t           target;
  CFMutableDataRef   input, output;
  CGDataProviderRef  provider;
  CGDataConsumerRef  consumer;
  CGPDFDocumentRef   document;
  CGContextRef       pdf;
  CGRect             media;

  setbuf(stderr, NULL);

  if (argc < 6 || argc > 7)
  {
    fprintf(stderr, "Usage: %s job-id user title copies options [file]\n", argv[0]);
    return (1);
  }

  if (argc == 7 && (fd = open(argv[6], O_RDONLY)) < 0)
  {
    fprintf(stderr, "ERROR: Impossible d'ouvrir le fichier PDF : %s\n", strerror(errno));
    return (1);
  }

  input = read_input(fd);
  if (fd)
    close(fd);

  if (!input)
  {
    fputs("ERROR: Lecture du document impossible.\n", stderr);
    return (1);
  }

  load_target(argv[5], &target);

  provider = CGDataProviderCreateWithCFData(input);
  document = provider ? CGPDFDocumentCreateWithProvider(provider) : NULL;
  pages    = document && CGPDFDocumentIsUnlocked(document) ? CGPDFDocumentGetNumberOfPages(document) : 0;

  for (i = 1; i <= pages && target.enabled; i ++)
  {
    CGSize size = page_size(CGPDFDocumentGetPage(document, i));

    if (!fits(size, &target) && size.width <= MAX_PAGE_POINTS && size.height <= MAX_PAGE_POINTS)
      oversized ++;
  }

  /* Rien à ajuster (ou document illisible ici) : le fichier part tel quel, la suite de la chaîne décidera. */
  if (!oversized)
  {
    if (write_all(CFDataGetBytePtr(input), (size_t)CFDataGetLength(input)))
    {
      fputs("ERROR: Envoi du document impossible.\n", stderr);
      status = 1;
    }
    goto done;
  }

  fprintf(stderr, "INFO: Ajustement de %zu page(s) à l'étiquette.\n", oversized);

  output   = CFDataCreateMutable(kCFAllocatorDefault, 0);
  consumer = CGDataConsumerCreateWithCFData(output);
  media    = CGRectMake(0, 0, target.width, target.height);
  pdf      = CGPDFContextCreate(consumer, &media, NULL);

  for (i = 1; i <= pages; i ++)
  {
    CGPDFPageRef page = CGPDFDocumentGetPage(document, i);
    CGSize       size = page_size(page);

    if (fits(size, &target) || size.width > MAX_PAGE_POINTS || size.height > MAX_PAGE_POINTS)
      draw_unchanged(pdf, page, size);
    else
      draw_fitted(pdf, page, size, &target, (int)i);
  }

  CGPDFContextClose(pdf);
  CGContextRelease(pdf);
  CGDataConsumerRelease(consumer);

  if (write_all(CFDataGetBytePtr(output), (size_t)CFDataGetLength(output)))
  {
    fputs("ERROR: Envoi du document impossible.\n", stderr);
    status = 1;
  }

  CFRelease(output);

done:
  if (document)
    CGPDFDocumentRelease(document);
  if (provider)
    CGDataProviderRelease(provider);
  CFRelease(input);

  return (status);
}
