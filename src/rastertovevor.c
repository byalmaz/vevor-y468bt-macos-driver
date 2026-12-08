/*
 * rastertovevor — filtre CUPS natif pour l'imprimante d'étiquettes VEVOR Y468BT.
 *
 * Convertit le raster CUPS (8 bits, niveaux de gris, 300 dpi) en commandes TSPL.
 * Pour une page non vide et avec les réglages par défaut, la sortie est identique
 * octet pour octet à celle du pilote constructeur. En plus de celui-ci :
 *   - tramage des images en niveaux de gris (option "Tramage") ;
 *   - les étiquettes vides ne sont pas imprimées (option "SkipBlankLabels") ;
 *   - sur papier continu, la fin vide de la page peut être coupée (option "SavePaper") ;
 *   - les étiquettes identiques qui se suivent peuvent être envoyées une seule fois
 *     et répétées par l'imprimante (option "PrinterCopies").
 *
 * Usage (appelé par CUPS) : rastertovevor job user title copies options [file]
 */

#include <cups/cups.h>
#include <cups/ppd.h>
#include <cups/raster.h>
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#define DOTS_PER_MM     12      /* 300 dpi, arrondi comme le fait l'imprimante */
#define WAKEUP_BYTES    200     /* octets nuls envoyés avant chaque étiquette */
#define BLACK_MAX       200     /* gris <= 200 : point noir ; au-delà : blanc */
#define MAX_PIXELS      (256u * 1024u * 1024u)

/* Tramage automatique : seules les zones de gris assez larges sont tramées. */
#define TONE_MIN        64      /* en dessous : noir franc */
#define TONE_MAX        223     /* au-dessus : blanc franc */
#define TONE_RADIUS     4       /* une zone de gris doit faire au moins 9 points de large */

/* Économie de papier continu : on garde 3 mm après la dernière ligne imprimée, et au moins 10 mm. */
#define TRIM_MARGIN     (3 * DOTS_PER_MM)
#define TRIM_MIN_HEIGHT (10 * DOTS_PER_MM)

typedef enum { TRACK_GAP, TRACK_BLINE, TRACK_CONTINUOUS } tracking_t;
typedef enum { HALFTONE_THRESHOLD, HALFTONE_DIFFUSION, HALFTONE_AUTO } halftone_t;

typedef struct
{
  tracking_t tracking;
  int        gap_height;        /* mm */
  int        gap_offset;        /* mm */
  char       density[8];        /* vide = réglage de l'imprimante */
  char       speed[8];          /* vide = réglage de l'imprimante */
  int        ref_x, ref_y;      /* mm */
  int        rotate;            /* 0 = droit, 1 = 180°, 2 = 90° horaire, 3 = 90° anti-horaire */
  int        auto_dotted;
  halftone_t halftone;
  int        skip_blank;        /* ne pas imprimer les étiquettes vides */
  int        save_paper;        /* papier continu : couper la fin vide */
  int        printer_copies;    /* étiquettes identiques consécutives : PRINT 1,n */
} settings_t;

/* Étiquette prête à être envoyée. */
typedef struct
{
  unsigned char *bitmap;
  unsigned      width, height, bytes;
  unsigned      copies;
} label_t;

/* Réglages de la tâche : choix du PPD et options reçues de CUPS. */
typedef struct
{
  ppd_file_t    *ppd;
  int           num_options;
  cups_option_t *options;
} job_t;

static volatile sig_atomic_t canceled = 0;

static void
cancel_job(int sig)
{
  (void)sig;
  canceled = 1;
}

static const char *
marked_choice(const job_t *job, const char *keyword)
{
  ppd_choice_t *choice = job->ppd ? ppdFindMarkedChoice(job->ppd, keyword) : NULL;

  if (choice)
    return (choice->choice);

  /* Option absente du PPD (PPD d'une version précédente, par exemple) : valeur reçue avec la tâche. */
  return (cupsGetOption(keyword, job->num_options, job->options));
}

static int
int_choice(const job_t *job, const char *keyword, int fallback)
{
  const char *value = marked_choice(job, keyword);

  return (value ? atoi(value) : fallback);
}

/* Copie un choix numérique ("8", "3.5") ; "Default" ou toute autre valeur donne une chaîne vide. */
static void
numeric_choice(const job_t *job, const char *keyword, const char *fallback, char *buf, size_t bufsize)
{
  const char *value = marked_choice(job, keyword);

  if (!value)
    value = fallback;

  if (strlen(value) >= bufsize || strspn(value, "0123456789.") != strlen(value))
    value = "";

  strlcpy(buf, value, bufsize);
}

static void
load_settings(const job_t *job, settings_t *s)
{
  const char *value;

  memset(s, 0, sizeof(*s));

  value = marked_choice(job, "zeMediaTracking");
  if (value && !strcmp(value, "Continuous"))
    s->tracking = TRACK_CONTINUOUS;
  else if (value && !strcmp(value, "BLine"))
    s->tracking = TRACK_BLINE;
  else
    s->tracking = TRACK_GAP;

  s->gap_height  = int_choice(job, "GapOrMarkHeight", 3);
  s->gap_offset  = int_choice(job, "GapOrMarkOffset", 0);
  s->ref_x       = int_choice(job, "AdjustHoriaontal", 0);
  s->ref_y       = int_choice(job, "AdjustVertical", 0);
  s->rotate      = int_choice(job, "Rotate", 0) & 3;
  s->auto_dotted = int_choice(job, "AutoDotted", 0) != 0;

  numeric_choice(job, "Darkness", "8", s->density, sizeof(s->density));
  numeric_choice(job, "zePrintRate", "3.5", s->speed, sizeof(s->speed));
  if (!strcmp(s->speed, "1"))
    strlcpy(s->speed, "2", sizeof(s->speed));     /* le pilote constructeur envoie 2 pour le choix "1" */

  value = marked_choice(job, "Tramage");
  if (value && !strcmp(value, "Diffusion"))
    s->halftone = HALFTONE_DIFFUSION;
  else if (value && !strcmp(value, "Auto"))
    s->halftone = HALFTONE_AUTO;
  else
    s->halftone = HALFTONE_THRESHOLD;

  s->skip_blank     = int_choice(job, "SkipBlankLabels", 1) != 0;
  s->save_paper     = int_choice(job, "SavePaper", 0) != 0;
  s->printer_copies = int_choice(job, "PrinterCopies", 0) != 0;
}

/*
 * Érosion binaire par un carré de (2 * radius + 1) points de côté, sur place.
 * Hors de l'image, tout est considéré à 1. run doit contenir max(width, height) entiers.
 */
static void
erode(unsigned char *mask, unsigned width, unsigned height, unsigned radius, unsigned *run)
{
  unsigned x, y, first, last;

  for (y = 0; y < height; y ++)
  {
    unsigned char *row = mask + (size_t)y * width;

    for (x = 0; x < width; x ++)
      run[x] = row[x] ? (x ? run[x - 1] : 0) + 1 : 0;

    for (x = 0; x < width; x ++)
    {
      first  = x > radius ? x - radius : 0;
      last   = x + radius < width ? x + radius : width - 1;
      row[x] = run[last] >= last - first + 1;
    }
  }

  for (x = 0; x < width; x ++)
  {
    unsigned char *column = mask + x;

    for (y = 0; y < height; y ++)
      run[y] = column[(size_t)y * width] ? (y ? run[y - 1] : 0) + 1 : 0;

    for (y = 0; y < height; y ++)
    {
      first = y > radius ? y - radius : 0;
      last  = y + radius < height ? y + radius : height - 1;
      column[(size_t)y * width] = run[last] >= last - first + 1;
    }
  }
}

/*
 * Repère les zones de gris à tramer : les points ni presque noirs ni presque blancs qui
 * appartiennent à une zone d'au moins 9 points de large (ouverture morphologique).
 * Les contours lissés du texte et des codes-barres, trop fins, n'en font donc pas partie.
 */
static unsigned char *
tone_mask(const unsigned char *pixels, unsigned width, unsigned height)
{
  size_t        i, count = (size_t)width * height;
  unsigned char *mask = malloc(count);
  unsigned      *run = malloc((width > height ? width : height) * sizeof(unsigned));

  if (!mask || !run)
  {
    free(mask);
    free(run);
    return (NULL);
  }

  for (i = 0; i < count; i ++)
    mask[i] = pixels[i] >= TONE_MIN && pixels[i] <= TONE_MAX;

  erode(mask, width, height, TONE_RADIUS, run);

  /* Dilatation = érosion du complément. */
  for (i = 0; i < count; i ++)
    mask[i] = !mask[i];

  erode(mask, width, height, TONE_RADIUS, run);

  for (i = 0; i < count; i ++)
    mask[i] = !mask[i];

  free(run);
  return (mask);
}

/*
 * Diffusion d'erreur de Floyd-Steinberg, sur place ; laisse 0 (noir) ou 255 (blanc).
 * Avec un masque, seuls les points du masque sont tramés : les autres gardent le seuil habituel.
 */
static int
dither_page(unsigned char *pixels, unsigned width, unsigned height, const unsigned char *mask)
{
  int      *errors = calloc((size_t)width + 2, 2 * sizeof(int));
  int      *cur, *next, *swap;
  unsigned x, y;

  if (!errors)
    return (-1);

  cur  = errors;
  next = errors + width + 2;

  for (y = 0; y < height; y ++)
  {
    unsigned char *row = pixels + (size_t)y * width;

    memset(next, 0, ((size_t)width + 2) * sizeof(int));

    for (x = 0; x < width; x ++)
    {
      int value, out, err;

      if (mask && !mask[(size_t)y * width + x])
      {
        row[x] = row[x] <= BLACK_MAX ? 0 : 255;
        continue;
      }

      value = row[x] + cur[x + 1] / 16;
      out   = value > 127 ? 255 : 0;
      err   = value - out;

      row[x]       = (unsigned char)out;
      cur[x + 2]  += err * 7;
      next[x]     += err * 3;
      next[x + 1] += err * 5;
      next[x + 2] += err;
    }

    swap = cur; cur = next; next = swap;
  }

  free(errors);
  return (0);
}

/*
 * Produit l'image 1 bit attendue par BITMAP : bit à 1 = blanc, poids fort à gauche,
 * fin de ligne complétée par du blanc. La rotation est appliquée ici.
 */
static unsigned char *
make_bitmap(const unsigned char *pixels, unsigned width, unsigned height, int rotate, int threshold,
            unsigned *out_width, unsigned *out_height, unsigned *out_bytes)
{
  unsigned      ow = (rotate & 2) ? height : width;
  unsigned      oh = (rotate & 2) ? width : height;
  unsigned      bytes = (ow + 7) / 8;
  unsigned      x, y;
  unsigned char *bitmap = malloc((size_t)bytes * oh);

  if (!bitmap)
    return (NULL);

  memset(bitmap, 0xff, (size_t)bytes * oh);

  for (y = 0; y < oh; y ++)
  {
    unsigned char *line = bitmap + (size_t)y * bytes;

    for (x = 0; x < ow; x ++)
    {
      unsigned sx, sy;

      switch (rotate)
      {
        default : sx = x;             sy = y;              break;
        case 1  : sx = width - 1 - x; sy = height - 1 - y; break;
        case 2  : sx = y;             sy = height - 1 - x; break;
        case 3  : sx = width - 1 - y; sy = x;              break;
      }

      if (pixels[(size_t)sy * width + sx] <= threshold)
        line[x / 8] &= (unsigned char)~(0x80 >> (x & 7));
    }
  }

  *out_width  = ow;
  *out_height = oh;
  *out_bytes  = bytes;

  return (bitmap);
}

static int
is_blank(const unsigned char *data, size_t size)
{
  size_t i;

  for (i = 0; i < size; i ++)
    if (data[i] != 0xff)
      return (0);

  return (1);
}

/* Hauteur à imprimer une fois la fin vide retirée (papier continu). */
static unsigned
trimmed_height(const unsigned char *bitmap, unsigned bytes, unsigned height)
{
  unsigned rows = height;

  while (rows > 0 && is_blank(bitmap + (size_t)(rows - 1) * bytes, bytes))
    rows --;

  rows += TRIM_MARGIN;
  if (rows < TRIM_MIN_HEIGHT)
    rows = TRIM_MIN_HEIGHT;

  return (rows < height ? rows : height);
}

static int
write_label(const settings_t *s, const label_t *label)
{
  static const unsigned char wakeup[WAKEUP_BYTES] = { 0 };
  const unsigned char        *bitmap = label->bitmap;
  unsigned                   width = label->width, height = label->height, bytes = label->bytes;

  fwrite(wakeup, 1, sizeof(wakeup), stdout);

  printf("SIZE %u mm,%u mm\r\n", (width + DOTS_PER_MM - 1) / DOTS_PER_MM, (height + DOTS_PER_MM - 1) / DOTS_PER_MM);
  printf("REFERENCE %d,%d\r\n", s->ref_x * DOTS_PER_MM, s->ref_y * DOTS_PER_MM);

  if (s->tracking == TRACK_CONTINUOUS)
    fputs("GAP 0 mm,0 mm\r\n", stdout);
  else
    printf("%s %d mm,%d mm\r\n", s->tracking == TRACK_BLINE ? "BLINE" : "GAP", s->gap_height, s->gap_offset);

  if (s->density[0])
    printf("DENSITY %s\r\n", s->density);
  if (s->speed[0])
    printf("SPEED %s\r\n", s->speed);

  printf("SETC AUTODOTTED %s\r\n", s->auto_dotted ? "ON" : "OFF");
  fputs("SETC PAUSEKEY ON\r\n", stdout);
  fputs("SETC WATERMARK OFF\r\n", stdout);
  fputs("CLS\r\n", stdout);

  printf("BITMAP 0,0,%u,%u,1,", bytes, height);
  fwrite(bitmap, 1, (size_t)bytes * height, stdout);
  printf("\nPRINT 1,%u\r\n", label->copies);

  return (fflush(stdout) || ferror(stdout) ? -1 : 0);
}

/* Envoie l'étiquette en attente, s'il y en a une, puis la libère. */
static int
flush_label(const settings_t *s, label_t *label)
{
  int result = 0;

  if (label->bitmap)
  {
    if (label->copies > 1)
      fprintf(stderr, "DEBUG: Étiquette envoyée une fois, répétée %u fois par l'imprimante.\n", label->copies);

    result = write_label(s, label);
    free(label->bitmap);
    label->bitmap = NULL;

    if (result)
      fputs("ERROR: Envoi des données à l'imprimante impossible.\n", stderr);
  }

  return (result);
}

int
main(int argc, char *argv[])
{
  int                 fd = 0;
  cups_raster_t       *ras;
  cups_page_header2_t header;
  job_t               job = { NULL, 0, NULL };
  settings_t          settings;
  label_t             pending = { NULL, 0, 0, 0, 0 };
  struct sigaction    action;
  int                 page = 0;
  int                 status = 0;

  setbuf(stderr, NULL);

  if (argc < 6 || argc > 7)
  {
    fprintf(stderr, "Usage: %s job-id user title copies options [file]\n", argv[0]);
    return (1);
  }

  if (argc == 7 && (fd = open(argv[6], O_RDONLY)) < 0)
  {
    fprintf(stderr, "ERROR: Impossible d'ouvrir le fichier raster : %s\n", strerror(errno));
    return (1);
  }

  memset(&action, 0, sizeof(action));
  action.sa_handler = cancel_job;
  sigaction(SIGTERM, &action, NULL);
  signal(SIGPIPE, SIG_IGN);

  job.num_options = cupsParseOptions(argv[5], 0, &job.options);

  if ((job.ppd = ppdOpenFile(getenv("PPD"))) != NULL)
  {
    ppdMarkDefaults(job.ppd);
    cupsMarkOptions(job.ppd, job.num_options, job.options);
  }
  else
    fputs("DEBUG: Fichier PPD introuvable, réglages par défaut utilisés.\n", stderr);

  load_settings(&job, &settings);
  cupsFreeOptions(job.num_options, job.options);

  if ((ras = cupsRasterOpen(fd, CUPS_RASTER_READ)) == NULL)
  {
    fputs("ERROR: Flux raster illisible.\n", stderr);
    return (1);
  }

  while (!canceled && cupsRasterReadHeader2(ras, &header))
  {
    unsigned      width = header.cupsWidth, height = header.cupsHeight;
    unsigned      y;
    unsigned char *pixels;
    label_t       label;
    int           inverted, dithered = 0;

    page ++;
    fprintf(stderr, "DEBUG: %ux%u points, %u bits/pixel, espace couleur %d\n", width, height,
            header.cupsBitsPerPixel, (int)header.cupsColorSpace);

    if (!width || !height || (uint64_t)width * height > MAX_PIXELS)
    {
      fputs("ERROR: Dimensions d'étiquette invalides.\n", stderr);
      status = 1;
      break;
    }

    if (header.cupsBitsPerPixel != 8 || header.cupsBytesPerLine != width ||
        (header.cupsColorSpace != CUPS_CSPACE_W && header.cupsColorSpace != CUPS_CSPACE_SW &&
         header.cupsColorSpace != CUPS_CSPACE_K))
    {
      fputs("ERROR: Format raster non pris en charge (8 bits niveaux de gris attendu).\n", stderr);
      status = 1;
      break;
    }

    inverted = header.cupsColorSpace == CUPS_CSPACE_K;

    if ((pixels = malloc((size_t)width * height)) == NULL)
    {
      fputs("ERROR: Mémoire insuffisante.\n", stderr);
      status = 1;
      break;
    }

    for (y = 0; y < height && !canceled; y ++)
    {
      if (cupsRasterReadPixels(ras, pixels + (size_t)y * width, width) < width)
      {
        fputs("ERROR: Données raster incomplètes.\n", stderr);
        status = 1;
        break;
      }
    }

    if (status || canceled)
    {
      free(pixels);
      break;
    }

    if (inverted)
    {
      size_t i, count = (size_t)width * height;

      for (i = 0; i < count; i ++)
        pixels[i] = (unsigned char)~pixels[i];
    }

    if (settings.halftone != HALFTONE_THRESHOLD)
    {
      unsigned char *mask = settings.halftone == HALFTONE_AUTO ? tone_mask(pixels, width, height) : NULL;

      if ((settings.halftone == HALFTONE_AUTO && !mask) || dither_page(pixels, width, height, mask))
        fputs("DEBUG: Tramage ignoré (mémoire insuffisante).\n", stderr);
      else
        dithered = 1;

      free(mask);
    }

    label.copies = 1;
    label.bitmap = make_bitmap(pixels, width, height, settings.rotate, dithered ? 127 : BLACK_MAX,
                               &label.width, &label.height, &label.bytes);
    free(pixels);

    if (!label.bitmap)
    {
      fputs("ERROR: Mémoire insuffisante.\n", stderr);
      status = 1;
      break;
    }

    if (settings.skip_blank && is_blank(label.bitmap, (size_t)label.bytes * label.height))
    {
      fprintf(stderr, "INFO: Page %d vide : aucune étiquette imprimée.\n", page);
      free(label.bitmap);
      continue;
    }

    fprintf(stderr, "PAGE: %d 1\n", page);
    fprintf(stderr, "INFO: Impression de l'étiquette %d.\n", page);

    if (settings.save_paper && settings.tracking == TRACK_CONTINUOUS)
      label.height = trimmed_height(label.bitmap, label.bytes, label.height);

    /* Même étiquette que la précédente : l'imprimante la répétera, inutile de la renvoyer. */
    if (settings.printer_copies && pending.bitmap && pending.width == label.width &&
        pending.height == label.height &&
        !memcmp(pending.bitmap, label.bitmap, (size_t)label.bytes * label.height))
    {
      pending.copies ++;
      free(label.bitmap);
      continue;
    }

    if (flush_label(&settings, &pending))
    {
      free(label.bitmap);
      status = 1;
      break;
    }

    pending = label;

    if (!settings.printer_copies && flush_label(&settings, &pending))
    {
      status = 1;
      break;
    }
  }

  if (!status && !canceled && flush_label(&settings, &pending))
    status = 1;

  free(pending.bitmap);

  cupsRasterClose(ras);
  if (fd)
    close(fd);
  if (job.ppd)
    ppdClose(job.ppd);

  if (!status && !page)
  {
    fputs("ERROR: Aucune page à imprimer.\n", stderr);
    status = 1;
  }

  if (!status)
    fputs(canceled ? "INFO: Impression annulée.\n" : "INFO: Prêt à imprimer.\n", stderr);

  return (status);
}
