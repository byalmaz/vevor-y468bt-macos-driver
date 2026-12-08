/*
 * usbprobe — dialogue direct en USB avec la VEVOR Y468BT (classe imprimante, bidirectionnelle).
 *
 * usage : usbprobe                 affiche les descripteurs et l'état du port
 *         usbprobe <cmd> [...]     envoie chaque commande et affiche la réponse
 *
 * Dans une commande : \e = ESC, \r, \n, \xNN sont interprétés.
 */

#include <CoreFoundation/CoreFoundation.h>
#include <IOKit/IOCFPlugIn.h>
#include <IOKit/IOKitLib.h>
#include <IOKit/usb/IOUSBLib.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define VENDOR_ID   0x5958
#define PRODUCT_ID  0x0468
#define TIMEOUT_MS  1200

static int
int_property(io_service_t service, CFStringRef key)
{
  int         value = -1;
  CFNumberRef number = IORegistryEntryCreateCFProperty(service, key, kCFAllocatorDefault, 0);

  if (number)
  {
    CFNumberGetValue(number, kCFNumberIntType, &value);
    CFRelease(number);
  }

  return (value);
}

static io_service_t
find_interface(void)
{
  io_iterator_t iter;
  io_service_t  service, found = 0;

  if (IOServiceGetMatchingServices(kIOMainPortDefault, IOServiceMatching("IOUSBHostInterface"), &iter) != KERN_SUCCESS)
    return (0);

  while ((service = IOIteratorNext(iter)) != 0)
  {
    if (!found && int_property(service, CFSTR("idVendor")) == VENDOR_ID &&
        int_property(service, CFSTR("idProduct")) == PRODUCT_ID && int_property(service, CFSTR("bInterfaceClass")) == 7)
      found = service;
    else
      IOObjectRelease(service);
  }

  IOObjectRelease(iter);
  return (found);
}

static size_t
unescape(const char *in, unsigned char *out, size_t outsize)
{
  size_t n = 0;

  while (*in && n < outsize)
  {
    if (*in == '\\' && in[1])
    {
      in ++;
      if (*in == 'e')      out[n ++] = 0x1b;
      else if (*in == 'r') out[n ++] = '\r';
      else if (*in == 'n') out[n ++] = '\n';
      else if (*in == 'x' && in[1] && in[2])
      {
        char hex[3] = { in[1], in[2], 0 };
        out[n ++] = (unsigned char)strtol(hex, NULL, 16);
        in += 2;
      }
      else                 out[n ++] = (unsigned char)*in;
      in ++;
    }
    else
      out[n ++] = (unsigned char)*in ++;
  }

  return (n);
}

static void
dump(const char *label, const unsigned char *data, size_t len)
{
  size_t i;

  printf("%s (%zu octets) : ", label, len);
  for (i = 0; i < len; i ++)
    printf("%02x ", data[i]);
  printf(" |");
  for (i = 0; i < len; i ++)
    putchar(data[i] >= 32 && data[i] < 127 ? data[i] : '.');
  puts("|");
}

int
main(int argc, char *argv[])
{
  io_service_t              service = find_interface();
  IOCFPlugInInterface       **plugin = NULL;
  IOUSBInterfaceInterface   **intf = NULL;
  SInt32                    score;
  UInt8                     num_endpoints = 0, pipe, pipe_in = 0, pipe_out = 0, intf_number = 0;
  IOReturn                  err;
  int                       i;

  if (!service)
  {
    fputs("Imprimante introuvable sur l'USB (éteinte ou débranchée ?).\n", stderr);
    return (1);
  }

  err = IOCreatePlugInInterfaceForService(service, kIOUSBInterfaceUserClientTypeID, kIOCFPlugInInterfaceID, &plugin, &score);
  IOObjectRelease(service);
  if (err != kIOReturnSuccess || !plugin)
  {
    fprintf(stderr, "Accès à l'interface USB refusé (0x%08x).\n", err);
    return (1);
  }

  (*plugin)->QueryInterface(plugin, CFUUIDGetUUIDBytes(kIOUSBInterfaceInterfaceID), (LPVOID *)&intf);
  (*plugin)->Release(plugin);
  if (!intf)
  {
    fputs("Interface USB indisponible.\n", stderr);
    return (1);
  }

  if ((err = (*intf)->USBInterfaceOpen(intf)) != kIOReturnSuccess)
  {
    fprintf(stderr, "Ouverture de l'interface impossible (0x%08x) : une impression est peut-être en cours.\n", err);
    (*intf)->Release(intf);
    return (1);
  }

  (*intf)->GetInterfaceNumber(intf, &intf_number);
  (*intf)->GetNumEndpoints(intf, &num_endpoints);
  printf("Interface %u ouverte, %u canaux :\n", intf_number, num_endpoints);

  for (pipe = 1; pipe <= num_endpoints; pipe ++)
  {
    UInt8  direction, number, type, interval;
    UInt16 max_packet;

    if ((*intf)->GetPipeProperties(intf, pipe, &direction, &number, &type, &max_packet, &interval) != kIOReturnSuccess)
      continue;

    printf("  canal %u : %s, type %u, paquets de %u octets\n", pipe,
           direction == kUSBIn ? "imprimante -> Mac" : "Mac -> imprimante", type, max_packet);

    if (type == kUSBBulk && direction == kUSBIn)
      pipe_in = pipe;
    else if (type == kUSBBulk && direction == kUSBOut)
      pipe_out = pipe;
  }

  /* Requête standard de la classe imprimante : état du port (papier, sélection, erreur). */
  {
    IOUSBDevRequest request;
    UInt8           status = 0;

    memset(&request, 0, sizeof(request));
    request.bmRequestType = USBmakebmRequestType(kUSBIn, kUSBClass, kUSBInterface);
    request.bRequest      = 1;
    request.wIndex        = intf_number;
    request.wLength       = 1;
    request.pData         = &status;

    if ((*intf)->ControlRequest(intf, 0, &request) == kIOReturnSuccess)
      printf("État du port : 0x%02x (papier %s, %s, %s)\n", status, status & 0x20 ? "absent" : "présent",
             status & 0x10 ? "sélectionnée" : "non sélectionnée", status & 0x08 ? "pas d'erreur" : "erreur");
    else
      puts("État du port : pas de réponse.");
  }

  for (i = 1; i < argc && pipe_out; i ++)
  {
    unsigned char command[256], reply[1024];
    size_t        len = unescape(argv[i], command, sizeof(command));
    UInt32        size;

    printf("\n> %s\n", argv[i]);

    if ((err = (*intf)->WritePipeTO(intf, pipe_out, command, (UInt32)len, TIMEOUT_MS, TIMEOUT_MS)) != kIOReturnSuccess)
    {
      printf("  envoi impossible (0x%08x)\n", err);
      (*intf)->ClearPipeStallBothEnds(intf, pipe_out);
      continue;
    }

    if (!pipe_in)
      continue;

    size = sizeof(reply);
    err  = (*intf)->ReadPipeTO(intf, pipe_in, reply, &size, TIMEOUT_MS, TIMEOUT_MS);

    if (err == kIOReturnSuccess && size > 0)
      dump("  réponse", reply, size);
    else if (err == kIOReturnSuccess)
      puts("  réponse vide");
    else
    {
      printf("  pas de réponse (%s)\n", err == kIOUSBTransactionTimeout ? "délai dépassé" : "erreur");
      (*intf)->ClearPipeStallBothEnds(intf, pipe_in);
    }
  }

  (*intf)->USBInterfaceClose(intf);
  (*intf)->Release(intf);

  return (0);
}
