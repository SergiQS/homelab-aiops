# Registro de incidentes — homelab-aiops

Incidentes encontrados durante la Fase 0 (preparación del equipo y la VM).
Formato: síntoma → diagnóstico → causa → solución → aprendizaje.

**Entorno:** PC con Windows 10 Pro (Intel Core 6.ª gen, 4 núcleos, 16 GB RAM) · VirtualBox 7.2 · VM `homelab` con Ubuntu Server 26.04 LTS (9 GB RAM, 3 vCPU, 80 GB) · acceso por SSH desde portátil Windows.

---

## INC-001 · Virtualización desactivada en la BIOS
**Fecha:** 2026-10-20
**Síntoma:** `msinfo32` mostraba "Virtualización habilitada en el firmware: No". Sin esto, VirtualBox no puede arrancar una VM de 64 bits.
**Diagnóstico:** el resto de requisitos de Hyper-V aparecían en "Sí", lo que confirmaba que el procesador soporta virtualización y que no había ningún hipervisor activo en Windows. El problema estaba solo en el firmware.
**Causa:** Intel VT-x desactivado por defecto en la BIOS de la placa (ASUS, BIOS American Megatrends).
**Solución:** activar *Intel Virtualization Technology* en la BIOS (Advanced → CPU Configuration).
**Aprendizaje:** antes de virtualizar, comprobar con `msinfo32` tanto el soporte del procesador como el estado en el firmware. Si aparece "Se ha detectado un hipervisor", hay Hyper-V/WSL activo y VirtualBox irá más lento.

---

## INC-002 · Instalador de Ubuntu atascado en "leyendo lista de paquetes"
**Fecha:** 2026-10-20
**Síntoma:** con la red en modo puente, el instalador obtenía IP por DHCP pero se quedaba indefinidamente en la prueba del mirror de descarga.
**Diagnóstico:** desde la shell del instalador, `ping 8.8.8.8` y `ping archive.ubuntu.com` respondían. Cambiar de mirror no lo solucionó.
**Causa:** no confirmada. La conectividad básica funcionaba, así que el fallo era más específico (sospechas: IPv6 o DNS en el entorno del instalador).
**Solución (workaround):** cambiar la VM a red NAT para completar la instalación y volver a modo puente al terminar.
**Aprendizaje:** que un `ping` funcione no garantiza que todo el tráfico funcione. Cuando un diagnóstico se alarga, un workaround documentado permite avanzar sin perder la pista.

---

## INC-003 · Volumen raíz con solo la mitad del disco
**Fecha:** 2026-10-20
**Síntoma:** tras la instalación, el sistema de archivos `/` no ocupaba los 80 GB del disco virtual.
**Diagnóstico:** `df -h /`.
**Causa:** el instalador de Ubuntu, con LVM, asigna por defecto solo una parte del grupo de volúmenes a `ubuntu-lv`.
**Solución:**
```bash
sudo lvextend -l +100%FREE -r /dev/ubuntu-vg/ubuntu-lv
```
Resultado: `/` pasa a 77 GB. La opción `-r` redimensiona también el sistema de archivos ext4, en caliente.
**Aprendizaje:** revisar siempre el resumen de almacenamiento del instalador. LVM permite corregirlo después sin reinstalar ni apagar.

---

## INC-004 · `apt update` falla: "Fallo temporal al resolver"
**Fecha:** 2026-10-20
**Síntoma:** `sudo apt update` devolvía `Fallo temporal al resolver «es.archive.ubuntu.com»` y `«security.ubuntu.com»` para todos los repositorios.
**Diagnóstico:** el mensaje apunta a resolución de nombres (DNS), no a un fallo de conexión ni de los servidores de Ubuntu.
**Causa:** la VM no tenía DNS configurado tras la instalación.
**Solución:** configuración de red explícita en netplan:
```yaml
# /etc/netplan/01-red.yaml
network:
  version: 2
  ethernets:
    enp0s3:
      dhcp4: true
      nameservers:
        addresses: [1.1.1.1, 8.8.8.8]
```
```bash
sudo chmod 600 /etc/netplan/01-red.yaml
sudo netplan apply
ping -c 3 archive.ubuntu.com
```
**Aprendizaje:** distinguir los tipos de error de red: "resolver" = DNS; "unreachable" = rutas/IP; "timeout" = algo bloquea o no responde.

---

## INC-005 · Aviso "Failed to connect to system scope bus via local transport" durante la actualización
**Fecha:** 2026-10-20
**Síntoma:** línea en rojo durante `apt upgrade`.
**Diagnóstico:**
```bash
sudo dpkg --configure -a     # sin salida: ningún paquete a medio configurar
sudo reboot
systemctl is-system-running  # running
```
**Causa:** durante la actualización se reinicia algún componente del sistema (dbus/systemd) y otro paquete intenta comunicarse con él en ese momento.
**Solución:** ninguna necesaria; verificado que el sistema queda en estado `running`.
**Aprendizaje:** no todo mensaje en rojo es un fallo. Verificar el estado real del sistema antes de actuar.

---

## INC-006 · Paquetes pendientes tras `apt upgrade`
**Fecha:** 2026-10-20
**Síntoma:** tras actualizar, `apt` indicaba 10 paquetes que se podían instalar.
**Causa:** actualizaciones escalonadas de Ubuntu (*phased updates*) o paquetes retenidos porque requieren dependencias nuevas.
**Solución:** si son *phased*, esperar; se instalan solos. Si son retenidos (*kept back*), `sudo apt full-upgrade`, revisando antes que no proponga eliminar paquetes.
**Aprendizaje:** `apt upgrade` es conservador a propósito; `full-upgrade` puede añadir o quitar paquetes.

---

## INC-007 · Timeout al conectar por SSH desde el portátil
**Fecha:** 2026-10-20
**Síntoma:** `ssh sergi@<IP>` daba timeout. La VM tenía IP y el servidor SSH funcionando.
**Diagnóstico:** comparar la IP del portátil (`ipconfig`) con la de la VM (`ip a`) y probar `ping` entre ambos.
**Causa:** el portátil estaba conectado a otro router, en una red distinta a la del PC que aloja la VM.
**Solución:** conectar el portátil al mismo router que el PC.
**Aprendizaje:** un timeout suele indicar que los paquetes no llegan (red distinta, cortafuegos), no un problema de credenciales. Pendiente: Tailscale para acceder desde cualquier red.

---

## INC-008 · Errores de sintaxis por mezclar PowerShell y CMD
**Fecha:** 2026-10-20 / 2026-10-21
**Síntomas:**
- Comando de PowerShell con errores de análisis porque `$_` se perdió al copiar y quedó `$.`.
- En CMD: "El nombre de archivo, el nombre de directorio o la sintaxis de la etiqueta del volumen no son correctos" al usar `$env:USERPROFILE`.
- En PowerShell: ruta `C:\Users\sergi\%USERPROFILE%\.ssh` no encontrada.

**Causa:** cada terminal usa su propia sintaxis de variables, y el copiado puede alterar caracteres especiales.
**Solución:** usar la sintaxis de cada terminal, o rutas relativas (`dir .ssh`) cuando ya se está en la carpeta de usuario.

| Terminal | Prompt | Variable de usuario |
|---|---|---|
| PowerShell | `PS C:\...>` | `$env:USERPROFILE` |
| CMD | `C:\...>` | `%USERPROFILE%` |

**Aprendizaje:** antes de ejecutar un comando, fijarse en qué terminal se está. Revisar que los caracteres especiales sobreviven al copiar y pegar.

---

## INC-009 · El alias `ssh homelab` no funcionaba: archivo `config.txt`
**Fecha:** 2026-10-21
**Síntoma:** el atajo definido en `~/.ssh/config` no se aplicaba.
**Diagnóstico:** `dir .ssh` mostraba `config.txt`.
**Causa:** el Bloc de notas añade `.txt` automáticamente, y el Explorador oculta las extensiones por defecto.
**Solución:**
```powershell
Rename-Item .ssh\config.txt config
```
**Aprendizaje:** activar "Extensiones de nombre de archivo" en el Explorador. Al guardar desde el Bloc de notas, escribir el nombre entre comillas (`"config"`).

---

## INC-010 · Aviso de `systemctl daemon-reload` al recargar SSH
**Fecha:** 2026-10-21
**Síntoma:** al ejecutar `sudo systemctl reload ssh`, systemd pedía ejecutar `daemon-reload`.
**Causa:** la actualización previa había modificado los archivos del servicio SSH y systemd tenía en memoria la versión anterior.
**Solución:**
```bash
sudo systemctl daemon-reload
sudo systemctl reload ssh
```
**Aprendizaje:** tras actualizar paquetes que incluyen servicios, systemd puede necesitar recargar sus definiciones.

---

## INC-011 · El PC del homelab "no enciende"
**Fecha:** 2026-10-22 / 2026-10-26
**Síntoma:** el PC parecía no encender: sin imagen y, aparentemente, sin corriente en los periféricos.
**Diagnóstico:**
1. El LED de la placa base se encendía con el PC apagado → la fuente daba corriente de reposo; enchufe, cable y fuente descartados como causa principal.
2. Tras desconectar y reasentar los conectores de la fuente, quitar un módulo de RAM y desconectar la unidad óptica, el teclado se encendía al arrancar → el PC sí arrancaba; el fallo era de **imagen**, no de corriente.
3. Monitor conectado por DisplayPort a la tarjeta gráfica: sin señal. Monitor conectado por HDMI a la salida de la placa base (gráficos integrados): imagen correcta.

**Causa:** sin confirmar entre la tarjeta gráfica (o su alimentación) y la conexión DisplayPort. El "no enciende" inicial pudo deberse a la fuente en protección o a un conector suelto, resuelto al reasentar.
**Solución:** usar la salida de vídeo de la placa base (gráficos integrados del procesador). Se vuelve a instalar el módulo de RAM retirado y se comprueba que Windows detecta 16 GB y la VM arranca.
**Pendiente:** probar la gráfica con su cable de alimentación bien conectado y salida HDMI para determinar si la tarjeta ha fallado.
**Aprendizaje:** separar "no hay corriente" de "no hay imagen". Si el teclado o los ventiladores reaccionan, el equipo enciende y el problema está en la cadena de vídeo. Cambiar un componente cada vez permite aislar la causa.

---

## Estado al cierre de la Fase 0
- VM operativa en modo puente, accesible por SSH con clave ed25519.
- Acceso por contraseña y login de root desactivados (`/etc/ssh/sshd_config.d/00-seguridad.conf`).
- IP fija mediante reserva DHCP en el router.
- Acceso remoto desde cualquier red con Tailscale.
- Windows: sin suspensión, arranque automático de la VM y scripts de pausa/reanudación.

## Fase 1 (en curso)
- k3s instalado: nodo `Ready`, pods del sistema en `Running` (~1 GB de RAM en reposo).
