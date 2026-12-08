/*
 * rastertovevor — filtre CUPS natif pour l'imprimante d'étiquettes VEVOR Y468BT.
 *
 * Convertit le raster CUPS (8 bits, niveaux de gris, 300 dpi) en commandes TSPL.
 * Par défaut, la sortie est identique octet pour octet à celle du pilote
 * constructeur ; l'option "Tramage" ajoute une diffusion d'erreur pour les
 * images en niveaux de gris.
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

typedef enum { TRACK_GAP, TRACK_BLINE, TRACK_CONTINUOUS } tracking_t;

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
  int        dither;
} settings_t;

static volatile sig_atomic_t canceled = 0;

static void
cancel_job(int sig)
{
  (void)sig;
  canceled = 1;
}

static const char *
marked_choice(ppd_file_t *ppd, const char *keyword)
{
  ppd_choice_t *choice = ppd ? ppdFindMarkedChoice(ppd, keyword) : NULL;

  return (choice ? choice->choice : NULL);
}

static int
int_choice(ppd_file_t *ppd, const char *keyword, int fallback)
{
  const char *value = marked_choice(ppd, keyword);

  return (value ? atoi(value) : fallback);
}

/* Copie un choix numérique ("8", "3.5") ; "Default" ou toute autre valeur donne une chaîne vide. */
static void
numeric_choice(ppd_file_t *ppd, const char *keyword, const char *fallback, char *buf, size_t bufsize)
{
  const char *value = marked_choice(ppd, keyword);

  if (!value)
    value = fallback;

  if (strlen(value) >= bufsize || strspn(value, "0123456789.") != strlen(value))
    value = "";

  strlcpy(buf, value, bufsize);
}

static void
load_settings(ppd_file_t *ppd, settings_t *s)
{
  const char *value;

  memset(s, 0, sizeof(*s));

  value = marked_choice(ppd, "zeMediaTracking");
  if (value && !strcmp(value, "Continuous"))
    s->tracking = TRACK_CONTINUOUS;
  else if (value && !strcmp(value, "BLine"))
    s->tracking = TRACK_BLINE;
  else
    s->tracking = TRACK_GAP;

  s->gap_height  = int_choice(ppd, "GapOrMarkHeight", 3);
  s->gap_offset  = int_choice(ppd, "GapOrMarkOffset", 0);
  s->ref_x       = int_choice(ppd, "AdjustHoriaontal", 0);
  s->ref_y       = int_choice(ppd, "AdjustVertical", 0);
  s->rotate      = int_choice(ppd, "Rotate", 0) & 3;
  s->auto_dotted = int_choice(ppd, "AutoDotted", 0) != 0;

  numeric_choice(ppd, "Darkness", "8", s->density, sizeof(s->density));
  numeric_choice(ppd, "zePrintRate", "3.5", s->speed, sizeof(s->speed));
  if (!strcmp(s->speed, "1"))
    strlcpy(s->speed, "2", sizeof(s->speed));     /* le pilote constructeur envoie 2 pour le choix "1" */

  value     = marked_choice(ppd, "Tramage");
  s->dither = value && !strcmp(value, "Diffusion");
}

/* Diffusion d'erreur de Floyd-Steinberg, sur place ; laisse 0 (noir) ou 255 (blanc). */
static int
dither_page(unsigned char *pixels, unsigned width, unsigned height)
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
      int value = row[x] + cur[x + 1] / 16;
      int out   = value > 127 ? 255 : 0;
      int err   = value - out;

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
write_label(const settings_t *s, const unsigned char *bitmap, unsigned width, unsigned height, unsigned bytes)
{
  static const unsigned char wakeup[WAKEUP_BYTES] = { 0 };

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
  fputs("\nPRINT 1,1\r\n", stdout);

  return (fflush(stdout) || ferror(stdout) ? -1 : 0);
}

int
main(int argc, char *argv[])
{
  int                 fd = 0;
  cups_raster_t       *ras;
  cups_page_header2_t header;
  ppd_file_t          *ppd;
  cups_option_t       *options = NULL;
  int                 num_options;
  settings_t          settings;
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

  if ((ppd = ppdOpenFile(getenv("PPD"))) != NULL)
  {
    ppdMarkDefaults(ppd);
    num_options = cupsParseOptions(argv[5], 0, &options);
    cupsMarkOptions(ppd, num_options, options);
    cupsFreeOptions(num_options, options);
  }
  else
    fputs("DEBUG: Fichier PPD introuvable, réglages par défaut utilisés.\n", stderr);

  load_settings(ppd, &settings);

  if ((ras = cupsRasterOpen(fd, CUPS_RASTER_READ)) == NULL)
  {
    fputs("ERROR: Flux raster illisible.\n", stderr);
    return (1);
  }

  while (!canceled && cupsRasterReadHeader2(ras, &header))
  {
    unsigned      width = header.cupsWidth, height = header.cupsHeight;
    unsigned      y, bm_width, bm_height, bm_bytes;
    unsigned char *pixels, *bitmap;
    int           inverted;

    page ++;
    fprintf(stderr, "PAGE: %d 1\n", page);
    fprintf(stderr, "INFO: Impression de l'étiquette %d.\n", page);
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

    if (settings.dither && dither_page(pixels, width, height))
      fputs("DEBUG: Tramage ignoré (mémoire insuffisante).\n", stderr);

    bitmap = make_bitmap(pixels, width, height, settings.rotate, settings.dither ? 127 : BLACK_MAX,
                         &bm_width, &bm_height, &bm_bytes);
    free(pixels);

    if (!bitmap)
    {
      fputs("ERROR: Mémoire insuffisante.\n", stderr);
      status = 1;
      break;
    }

    if (write_label(&settings, bitmap, bm_width, bm_height, bm_bytes))
    {
      fputs("ERROR: Envoi des données à l'imprimante impossible.\n", stderr);
      status = 1;
    }

    free(bitmap);

    if (status)
      break;
  }

  cupsRasterClose(ras);
  if (fd)
    close(fd);
  if (ppd)
    ppdClose(ppd);

  if (!status && !page)
  {
    fputs("ERROR: Aucune page à imprimer.\n", stderr);
    status = 1;
  }

  if (!status)
    fputs(canceled ? "INFO: Impression annulée.\n" : "INFO: Prêt à imprimer.\n", stderr);

  return (status);
}
