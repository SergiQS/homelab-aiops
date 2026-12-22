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

## INC-012 · Deploy key de GitHub sin permiso de escritura
**Fecha:** 2026-11-24
**Síntoma:** primer intento de añadir la clave copiado de forma incorrecta; en el segundo, la deploy key quedó creada sin "Allow write access", lo que impediría el `git push` desde la VM.
**Diagnóstico:** revisión de Settings → Deploy keys del repositorio. Con una clave de solo lectura, el `push` falla con `The key you are authenticating with has been marked as read only`.
**Causa:** la opción de escritura no se marcó al crear la clave. Las deploy keys no se pueden editar después.
**Solución:** borrar las deploy keys existentes (GitHub no admite la misma clave dos veces), volver a copiar la clave **pública** con `cat ~/.ssh/github_homelab.pub` y añadirla con "Allow write access". Verificación con `ssh -T git@github.com` y `git push -u origin main`.
**Aprendizaje:** una deploy key da acceso a un único repositorio (mínimo privilegio), y su permiso de escritura se decide al crearla. Copiar siempre la clave desde la terminal y comprobar que es la `.pub`.

---

## INC-013 · Pod de prueba en `ErrImagePull` / `ImagePullBackOff`
**Fecha:** 2026-11-25
**Síntoma:** un pod temporal (`kubectl run test ...`) quedaba alternando entre `ErrImagePull` e `ImagePullBackOff`. Al relanzarlo, `AlreadyExists`.
**Diagnóstico:** `kubectl describe pod test -n app` → en Events, fallo al descargar `redis:7.4-4-alpine`: la imagen no existe.
**Causa:** etiqueta de imagen mal escrita (`7.4-4-alpine` en lugar de `7.4-alpine`). El `--rm` no borra un pod que nunca llegó a arrancar.
**Solución:** `kubectl delete pod test -n app` y relanzar con la etiqueta correcta.
**Aprendizaje:** `ErrImagePull` = falló la descarga; `ImagePullBackOff` = Kubernetes espera cada vez más antes de reintentar. Los Events de `kubectl describe` dan la causa exacta.

---

## INC-014 · `pip install` falla: no hay versión compatible con Python 3.14
**Fecha:** 2026-11-26
**Síntoma:** `No matching distribution found for psycopg-binary==3.2.3` al instalar las dependencias de la API en la VM.
**Diagnóstico:** el mensaje lista las versiones disponibles, todas a partir de la 3.2.10.
**Causa:** Ubuntu 26.04 trae Python 3.14 y las versiones fijadas eran anteriores; no existen paquetes compilados (*wheels*) para esa versión de Python. FastAPI (vía `pydantic-core`) y `uvicorn` habrían fallado igual.
**Solución:** actualizar a versiones con *wheels* para 3.14 (`fastapi 0.121.3`, `uvicorn 0.38.0`, `psycopg 3.2.13`) y cambiar el Dockerfile a `python:3.14-slim` para igualar desarrollo y producción.
**Aprendizaje:** fijar versiones evita sorpresas, pero hay que revisarlas cuando cambia el entorno. Desarrollo y producción deben usar la misma versión del lenguaje.

---

## INC-015 · API caída (503) por AppArmor bloqueando señales dentro de los contenedores ✅ resuelto
**Fecha:** 2026-12-21 (detectado, mitigado y resuelto el mismo día)
**Contexto:** la VM se había migrado a otro PC porque el anterior se colgaba (apagados bruscos de la VM).
**Síntoma:** `curl http://localhost/health` → `503 Service Unavailable` con el texto `no available server`.

**Diagnóstico, siguiendo el camino de la petición de fuera hacia dentro:**
1. `curl -v`: la conexión al puerto 80 funciona; el 503 y `no available server` los devuelve **Traefik** → la regla del Ingress existe, pero el Service no tiene pods disponibles.
2. Hipótesis descartada: cambio de IP tras la migración. La `EXTERNAL-IP` de Traefik y la IP de `enp0s3` coinciden (la MAC se conservó).
3. `kubectl get pods -n app`: la API en `CrashLoopBackOff`; `postgres-0` en `Running` pero `0/1`.
4. `kubectl logs deploy/api`: `failed to resolve host 'postgres'` al arrancar (`lifespan`).
5. `nslookup` desde un pod `busybox`: `redis` se resuelve y `postgres` no → el DNS funciona. El Service de Postgres es *headless*: sin pods listos, su nombre no existe.
6. `kubectl describe pod postgres-0`: la sonda falla con `/run/postgresql:5432 - no response`.
7. `kubectl exec postgres-0 -- ps aux`: no hay procesos de Postgres, solo `gosu` (PID 1) con ~1 h de CPU en ~1 h de vida → atascado al 100 % de CPU en el cambio de usuario. Prueba aislada: `gosu postgres echo hola` también se cuelga.
8. Hipótesis descartada: VirtualBox sobre Hyper-V. El motor de ejecución es VT-x.
9. Mitigación parcial: arrancar Postgres como UID 70 (`securityContext.runAsUser`) para evitar `gosu`. Postgres arranca y recupera los datos (`redo done` sin errores), pero aborta con `FATAL: could not signal for checkpoint: Permission denied` y queda en `recovery mode`.
10. `sudo dmesg | grep 'apparmor="DENIED"'`: `operation="signal" profile="cri-containerd.apparmor.d" signal=urg peer="cri-containerd.apparmor.d//&unconfined"`.

**Causa:** el kernel de Ubuntu 26.04 `7.0.0-44-generic` (la regresión afecta a 7.0.0-42 a 7.0.0-44) etiqueta los procesos de los contenedores como `cri-containerd.apparmor.d//&unconfined` (perfil "apilado"). El perfil AppArmor que genera containerd solo permitía señales hacia el nombre exacto `cri-containerd.apparmor.d`, así que bloqueaba las señales entre procesos del **mismo contenedor**. Postgres usa **SIGURG** para comunicarse entre sus procesos, y los programas en Go (como `gosu`) la usan para repartir trabajo entre hilos: **un mismo fallo, dos síntomas**. El kernel nuevo se cargó al reiniciar la VM durante la migración: **la migración coincidió en el tiempo, pero no fue la causa**. Fallo conocido y documentado en containerd (issue #14485, corregido en el PR #14487) y en k3s (issue #15079).

**Cadena de fallos:**
```
AppArmor bloquea SIGURG → Postgres no termina la recuperación → pod no Ready
→ el nombre "postgres" desaparece del DNS → la API no arranca (CrashLoopBackOff)
→ Service "api" sin endpoints → Traefik responde 503
```

**Mitigación temporal (mismo día):** en `apps/postgres.yaml`, `securityContext.appArmorProfile.type: Unconfined` para Postgres, más `runAsUser: 70` para evitar `gosu`. Como el StatefulSet no sustituye un pod que no está listo, hubo que borrar `postgres-0` a mano tras cada `apply`.

**Solución definitiva:**
1. Instantánea de la VM antes de tocar nada.
2. Actualización de k3s de la rama 1.36 (containerd `v2.3.4`) a **`v1.37.4+k3s1`**, que incluye containerd **`v2.3.8`** con el perfil corregido. El `tls-san` se conservó por estar en `/etc/rancher/k3s/config.yaml`.
3. Reinicio de la VM para que el kernel descargue el perfil antiguo (containerd no recarga un perfil que ya está cargado).
4. Retirada de `appArmorProfile: Unconfined` de `apps/postgres.yaml` y recreación de `postgres-0`.
5. Versión de k3s fijada en `infra/k3s/install.sh`, con el `tls-san` escrito en `config.yaml`.

**Verificación:**
- `postgres-0` en `1/1` en 18 segundos, ya con AppArmor activo.
- `gosu postgres echo hola` responde al instante: el mismo arreglo resuelve los dos síntomas.
- `/health` → `{"postgres":"ok","redis":"ok"}`. Sin pérdida de datos.
- `dmesg`: ningún bloqueo `operation="signal"`. Los 10 bloqueos que quedan son de `comm="who"` leyendo `/etc/passwd` durante el arranque de la VM: perfil de Ubuntu para ese programa, sin relación con los contenedores.

**Se mantiene como mejora permanente:** Postgres se ejecuta como UID 70 (`runAsUser`, `runAsGroup`, `fsGroup`, `runAsNonRoot`) y con `timeoutSeconds: 5` en la sonda. Nunca se ejecuta como root y no depende de `gosu` para arrancar.

**Aprendizaje:**
- Separar la **mitigación** (quitar una protección para salir del paso) de la **solución** (arreglar la causa y restaurar la protección). La mitigación se documenta como temporal y se retira en cuanto hay solución.
- Antes de inventar un arreglo, buscar si el fallo es conocido: los mensajes exactos de `dmesg` llevaron directamente a los informes de containerd y k3s, y a la versión que lo corregía.
- Un número no es un diagnóstico: "10 bloqueos de AppArmor" tras el arreglo resultaron no tener relación. Hay que mirar qué hay detrás.
- El síntoma (un 503 en Traefik) apareció cinco pasos por delante de la causa (una señal bloqueada por el kernel). Seguir el camino de la petición capa a capa permitió llegar hasta ella.
- Formular hipótesis y descartarlas con datos (IP, Hyper-V) es tan útil como confirmarlas.
- Que la migración coincidiera en el tiempo no la convertía en la causa: correlación no es causalidad.
- Un "Permission denied" entre procesos del mismo usuario indica una capa de seguridad por encima de los permisos normales (AppArmor, SELinux, seccomp): hay que mirar `dmesg`.
- Un Service *headless* desaparece del DNS si no tiene pods listos; un Service normal conserva su IP.

---

## INC-016 · Grafana inaccesible: `ChunkLoadError` y `no available server` por falta de memoria
**Fecha:** 2026-12-21
**Síntoma:** al abrir Grafana, error del navegador `ChunkLoadError: Loading chunk ... failed`. Después, en algunas páginas (las más pesadas), Traefik respondía `no available server`.
**Diagnóstico:**
1. `ChunkLoadError` significa que el navegador no pudo descargar parte de la interfaz: o caché desactualizada, o Grafana reiniciándose mientras cargaba.
2. `kubectl describe pod -l app.kubernetes.io/name=grafana` → `Last State: Terminated, Reason: OOMKilled`.
3. `no available server` es el mismo mensaje de Traefik del INC-015: Grafana no estaba listo porque se estaba reiniciando.

**Causa:** límite de memoria de Grafana demasiado bajo (256 Mi). Al cargar paneles con muchos gráficos lo superaba y Kubernetes lo mataba. Además, la VM tenía solo ~5,5 GB de RAM tras la migración de PC (antes 9 GB), y VS Code Server ocupaba ~1,5 GB.
**Solución:**
- `grafana.resources.limits.memory: 512Mi` (y `requests.memory: 192Mi`) en `monitoring/kube-prometheus-stack-values.yaml`, aplicado con `helm upgrade`.
- RAM de la VM restaurada a 9 GB (9216 MB) en VirtualBox.
- Docker desactivado al arrancar (`systemctl disable --now docker docker.socket`); se arranca solo para construir imágenes. VS Code se cierra cuando no se está editando.

**Aprendizaje:**
- `requests` reserva memoria; `limits` es el máximo, y superarlo provoca `OOMKilled`. Para subir el margen hay que cambiar el límite.
- Un error en el navegador puede ser el síntoma visible de un reinicio en el servidor: comprobar `RESTARTS` y `Last State` antes de culpar al navegador.
- Tras migrar una VM, revisar que conserva los recursos asignados.
- `ps aux --sort=-%mem` identifica rápidamente qué consume la memoria.

---

## INC-017 · Prometheus ignoraba el ServiceMonitor de la API y no guardaba las métricas en disco
**Fecha:** 2026-12-21
**Síntoma:** en Grafana Explore, `up{namespace="app", job="api"}` devolvía `No data`, aunque la API exponía `/metrics` correctamente (`200 OK`).
**Diagnóstico, eslabón a eslabón (ServiceMonitor → Service → Prometheus):**
1. `kubectl get servicemonitor -n app`: el ServiceMonitor existe.
2. `kubectl get svc api -n app --show-labels` y `-o jsonpath='{.spec.ports}'`: el Service tiene la label `app=api` y el puerto se llama `http`.
3. `kubectl get prometheus -n monitoring -o jsonpath='{.items[0].spec.serviceMonitorSelector}'` → `{"matchLabels":{"release":"kps"}}`: Prometheus solo vigilaba los ServiceMonitors del propio chart.
4. `helm get values kps -n monitoring`: los tres `...SelectorNilUsesHelmValues: false` **y `storageSpec`** estaban colgando de `prometheus` en lugar de `prometheus.prometheusSpec`.

**Causa:** error de sangría en `monitoring/kube-prometheus-stack-values.yaml`. El YAML era válido, así que Helm no dio ningún error: simplemente colocó los ajustes donde el chart no los lee. Efecto secundario silencioso: **Prometheus guardaba las métricas en almacenamiento temporal** (`emptyDir`), sin el PVC de 5 GiB, y las habría perdido en cada reinicio.
**Solución:** mover los cuatro ajustes dentro de `prometheusSpec` y `helm upgrade`. Verificación: selector `{}`, PVC de Prometheus de 5Gi en `Bound`, y `up{namespace="app", job="api"}` = 1 para los dos pods.
**Aprendizaje:**
- En YAML, un error de sangría no siempre falla: puede producir un archivo válido que significa otra cosa.
- Comprobar lo que se aplicó de verdad: `helm get values` para Helm, `kubectl get ... -o yaml` para manifiestos.
- Un fallo silencioso solo se descubre comprobando el resultado final (aquí, buscar la API en Prometheus), no confiando en que "no hubo errores".
- `up` es la primera métrica a mirar para saber si Prometheus llega a un objetivo.

---

## INC-018 · Fallo en cascada: la caída de Redis (no crítico) tumbaba toda la API ✅ resuelto
**Fecha:** 2026-12-21 (detectado) / 2026-12-22 (resuelto)
**Origen:** prueba de caos provocada: `kubectl scale deployment redis -n app --replicas=0` con tráfico continuo hacia `/items`.
**Comportamiento esperado:** degradación controlada. Sin Redis, `/items` responde desde Postgres (`200`) y el contador `items_cache_total{result="error"}` sube.
**Síntoma:** los dos pods de la API pasaron a `0/1` y `curl http://localhost/items` devolvía `503 no available server` (Traefik). Las métricas de la API no mostraban errores: las peticiones no llegaban a la API.

**Diagnóstico:**
1. Primer intento invalidado: el bucle de tráfico se había parado antes de apagar Redis, así que la caída a 0 de las gráficas era falta de tráfico. Se repitió la prueba con dos terminales.
2. Con tráfico real: pods de la API `0/1` y `503` de Traefik durante el apagón.
3. Medición de cuánto tarda redis-py en fallar con la configuración original (`socket_timeout=2`): **3,7 s** con conexión rechazada y **8,4 s** sin respuesta. Por defecto la librería reintenta **3 veces** con *backoff* exponencial.

**Causa:** `/health` (usado como readiness) llamaba a `cache.ping()`, que tardaba varios segundos en fallar; la sonda tiene un `timeoutSeconds` de 1 s por defecto. Los pods dejaban de estar listos, el Service se quedaba sin endpoints y Traefik respondía 503. Una dependencia **opcional** se había convertido en **crítica** por un timeout.
```
Redis caído → cache.ping() tarda >1 s (timeout + 3 reintentos) → readiness falla
→ pods de la API no Ready → Service sin endpoints → Traefik 503 en todas las peticiones
```

**Solución (imagen `homelab-api:0.3.0`):**
- Endpoint **`/ready`** solo con dependencias críticas (Postgres), usado por la readiness (`timeoutSeconds: 2`). `/livez` para la liveness y `/health` para humanos y monitorización.
- Cliente de Redis que falla rápido: `socket_connect_timeout=0.5`, `socket_timeout=0.5`, `retry=Retry(NoBackoff(), 0)`.

**Fallo de observabilidad encontrado al verificar (corregido en `0.3.1`):** durante el apagón, `/items` respondía `200` pero `items_cache_total{result="error"}` se quedaba en 0. Causa: `CACHE.labels("error").inc` **sin paréntesis**. Python no da error: menciona el método sin llamarlo. La serie existía (la crea `.labels()`) pero nunca subía, así que **la métrica decía "sin errores" durante una caída real**. Ruff lo detecta con la regla B018 (grupo `B`, *bugbear*).

**Verificación final (`0.3.1`):** con Redis apagado, los pods de la API siguen `1/1`, `/items` responde `200` y la línea `error` sube a la misma altura que `/items`, sustituyendo a `hit`. Al volver Redis, `hit` se recupera y `error` vuelve a 0.

**Observación:** sin Redis, el rendimiento del bucle bajó de ~1,9 a ~0,65 peticiones/s: cada petición espera 0,5 s en `cache.get` y otros 0,5 s en `cache.setex` (en Kubernetes, un Service sin pods deja la conexión colgada hasta el timeout en lugar de rechazarla). Mejora pendiente: no llamar a `setex` si `get` acaba de fallar, o un *circuit breaker*.

**Aprendizaje:**
- La readiness debe comprobar solo lo imprescindible para atender peticiones; las dependencias opcionales no deben poder sacar un pod del servicio.
- Las librerías reintentan por defecto: el timeout efectivo puede ser muy superior al configurado. Medirlo.
- Cuando el fallo ocurre antes de llegar a la aplicación (Traefik), sus métricas no lo ven: hay que medir también en la entrada.
- Una métrica que nunca se ha visto cambiar no es de fiar: provocar el fallo y comprobar que la métrica lo refleja.
- Antes de buscar causas complejas, descartar las sencillas (¿había tráfico? ¿está desplegada la versión correcta? ¿he editado el archivo correcto?). `kubectl diff` antes de `apply`.
- Encontrado con una prueba de caos antes de que ocurriera de verdad.

---

## INC-019 · `NodeClockNotSynchronising`: el reloj de la VM se atrasaba decenas de segundos
**Fecha:** 2026-12-22
**Origen:** primera alerta real recibida en Telegram, de las reglas por defecto de kube-prometheus-stack (no provocada).
**Síntoma:** `NodeClockNotSynchronising` (warning): `min_over_time(node_timex_sync_status[5m]) == 0 and node_timex_maxerror_seconds >= 16`.
**Diagnóstico:**
- `chronyc sources -v`: los 5 servidores NTS de Canonical alcanzables (`Reach 377`) y uno seleccionado (`^*`). La red y el servicio funcionaban.
- `chronyc tracking`: `System time: 32.37 seconds slow` y `RMS offset: 15.0 seconds`. El reloj de la VM daba saltos hacia atrás y chrony los corregía despacio.

**Causa:** las VMs pierden tiempo cuando dejan de ejecutarse un rato (anfitrión suspendido, VM pausada o CPU saturada). Ubuntu configura chrony para **saltar** la hora solo durante el arranque; después solo la **ajusta suavemente** (*slew*), y con 30 s de desviación eso tarda minutos, durante los cuales el kernel informa de reloj no sincronizado. Causa probable de los saltos: el PC nuevo no tenía desactivada la suspensión de Windows (se configuró en el PC viejo y no se traslada al migrar la VM).
**Solución:**
- `/etc/chrony/conf.d/homelab.conf` con `makestep 1 -1` (saltar siempre que la desviación supere 1 s), `systemctl restart chrony` y `chronyc makestep`. Guardado en `infra/vm/chrony-homelab.conf`.
- Suspensión e hibernación de Windows desactivadas en el PC nuevo (`powercfg`).
- Verificación: `System time` en milisegundos y alerta **RESOLVED** en Telegram.

**Aprendizaje:**
- La primera alerta que no provoqué yo: las reglas por defecto del chart cubren problemas en los que no había pensado.
- Un reloj desviado descuadra logs, métricas y certificados: sin hora fiable no se pueden correlacionar fuentes al diagnosticar.
- Distinguir "no llega al servidor de hora" (red) de "llega pero corrige despacio" (configuración): `chronyc sources` frente a `chronyc tracking`.
- Al migrar una VM, la configuración del anfitrión (suspensión, arranque automático) no viaja con ella.
- El `runbook_url` de las alertas del chart enlaza una guía de diagnóstico: modelo para los runbooks de la Fase 4.

---

## INC-020 · El inyector de caos destapa tres fallos en las reglas de alerta ✅ resuelto
**Fecha:** 2026-12-22
**Origen:** primeras ejecuciones del inyector de caos (`chaos/run-now.sh`) contrastando las alertas recibidas con las `expected_alerts` de cada escenario.

**Resultados de la primera ronda:**
| Escenario | Esperado | Recibido |
|---|---|---|
| `kill-api-pod` | ninguna | ninguna ✅ |
| `redis-down` | `ApiCacheDegraded` | ✅ (tras añadir tráfico sintético) |
| `bad-image` | `PodImagePullFailing` | ✅ |
| `postgres-down` | `PostgresNotReady`, `ApiNoReadyPods` | solo `ApiNoReadyPods` ❌, y además `ApiHighErrorRate` (40 %) ⚠️ |

**Fallo 1 · Sin tráfico, el caos es invisible.** La primera prueba de `redis-down` no generó ninguna alerta: `ApiCacheDegraded` cuenta errores de caché, que solo existen si alguien pide `/items`. **Solución:** generador de tráfico sintético (`apps/loadgen.yaml`): un pod con `curl` que pide `/items` cada 2 s **a través de Traefik**, como un usuario real.

**Fallo 2 · `PostgresNotReady` no podía saltar al desaparecer el pod.** La regla usaba `kube_pod_status_ready{pod="postgres-0"} == 0`. Al escalar el StatefulSet a 0, el pod deja de existir y su serie desaparece; una serie inexistente no vale 0, así que la condición nunca se cumplía. **Solución:** preguntar al StatefulSet, que sigue existiendo: `kube_statefulset_status_replicas_ready{statefulset="postgres"} < 1`. Cubre tanto "pod caído" como "pod arrancado pero sin responder" (INC-015).

**Fallo 3 · `ApiHighErrorRate` contaba las sondas de Kubernetes.** Con la API fuera del servicio, las peticiones de usuarios se quedan en Traefik, pero kubelet sigue llamando a `/ready` (que responde 503) y a `/livez` (200). La tasa de errores era sobre todo tráfico de sondas: la alerta saltó por accidente y medía algo distinto de lo que ven los usuarios. **Solución:** excluir `/livez|/ready|/health` del numerador y del denominador.

**Errores al aplicar las correcciones (detectados revisando lo aplicado):**
- La nueva `PostgresNotReady` llegó a Telegram sin `severity` ni descripción: al sustituirla se perdieron `labels` y `annotations`.
- Las reglas nuevas se añadieron sin borrar las antiguas: dos `ApiHighErrorRate` y dos `PostgresNotReady`. Prometheus no da error con nombres duplicados; las evalúa todas. Detectado porque el `Source` de la alerta seguía mostrando la consulta antigua. Comprobación: `kubectl get prometheusrule homelab-app -n app -o yaml | grep "alert:" | sort | uniq -c`.

**Verificación final:** `postgres-down` → `PostgresNotReady` y `ApiNoReadyPods`, ambas con severidad y descripción, y sin `ApiHighErrorRate` (las peticiones de usuarios no llegan a la API, y ese caso lo cubre `ApiNoReadyPods`).

**Otros descubrimientos del diseño del inyector:**
- Las alertas del chart para despliegues atascados tardan ~25 min (10 min de `progressDeadlineSeconds` + 15 min de `for`): con fallos de 10 min nunca saltarían. Se añadió `PodImagePullFailing` (`ErrImageNeverPull` incluido, por `imagePullPolicy: Never`).
- El RESOLVED llega hasta 5 min tarde por `group_interval: 5m` de Alertmanager.

**Aprendizaje:**
- Una regla de alerta que nunca se ha visto saltar no es de fiar: el caos sirve tanto para probar la aplicación como la monitorización.
- "No existe" no es "vale 0" en PromQL: las alertas sobre objetos que pueden desaparecer deben apoyarse en su controlador (StatefulSet, Deployment).
- Una tasa de errores debe medir lo que ven los usuarios: excluir el tráfico interno (sondas, métricas).
- Sin tráfico no hay señal: la monitorización basada en peticiones necesita tráfico sintético.
- `ApiNoReadyPods` y `ApiHighErrorRate` se complementan: una mira a Kubernetes (fallo antes de llegar a la API) y otra a la API (fallos dentro de ella).

---

## Estado al cierre de la Fase 0
- VM operativa en modo puente, accesible por SSH con clave ed25519.
- Acceso por contraseña y login de root desactivados (`/etc/ssh/sshd_config.d/00-seguridad.conf`).
- IP fija mediante reserva DHCP en el router.
- Acceso remoto desde cualquier red con Tailscale.
- Windows: sin suspensión, arranque automático de la VM y scripts de pausa/reanudación.

## Fase 1 (en curso)
- k3s instalado: nodo `Ready`, pods del sistema en `Running` (~1 GB de RAM en reposo).
- Repositorio `homelab-aiops` en GitHub, con push desde la VM mediante deploy key.
- Redis (Deployment + Service), Postgres (StatefulSet + PVC + Secret) y API en FastAPI (2 réplicas, sondas de liveness y readiness, Ingress con Traefik).
- La VM se migró a otro PC en diciembre de 2026 porque el anterior se colgaba.
- Fase 2 completa: métricas (Prometheus, ServiceMonitor de la API), logs y eventos de Kubernetes (Loki + Alloy), Grafana, alertas propias a Telegram.
- Fase 3: inyector de caos (CronJob diario con RBAC limitado a `app`), cuatro escenarios validados y tráfico sintético.
- k3s actualizado a `v1.37.4+k3s1` (containerd `v2.3.8`) para corregir el INC-015; versión fijada en `infra/k3s/install.sh`.