# homelab-aiops

Homelab que se rompe a propósito cada día, con monitorización completa y un agente de IA que diagnostica los fallos y, cuando son conocidos, los resuelve solo.

Proyecto de aprendizaje orientado a roles DevOps / Cloud Engineer: infraestructura, Kubernetes, observabilidad, chaos engineering y automatización con IA.

> **Estado:** Fase 1 en curso (k3s instalado).

## Arquitectura

```mermaid
flowchart LR
    subgraph PC["PC de casa · Windows 10 Pro"]
        subgraph VM["VM homelab · Ubuntu Server 26.04 (VirtualBox)"]
            K3S["k3s"]
            APP["App de prueba<br/>API + Postgres + Redis"]
            MON["Prometheus · Loki<br/>Grafana · Alertmanager"]
            CHAOS["Inyector de caos"]
            AGENT["Agente IA"]
        end
    end
    LAPTOP["Portátil"] -- "SSH vía Tailscale" --> VM
    CHAOS -- "rompe" --> APP
    APP -- "métricas y logs" --> MON
    MON -- "alerta" --> AGENT
    AGENT -- "consulta" --> RUNBOOKS[("Runbooks")]
    AGENT -- "acciones predefinidas" --> APP
    AGENT -- "aviso" --> CHAT["Telegram / Discord"]
```

El diagrama muestra el objetivo final; las piezas de las fases 2 a 6 aún no existen (ver tabla de fases).

## Fases

| Fase | Contenido | Estado |
|---|---|---|
| 0 | VM, red, SSH con claves, IP fija, acceso remoto con Tailscale | ✅ |
| 1 | k3s + app de prueba (API en Python, Postgres, Redis) | 🔄 |
| 2 | Observabilidad: Prometheus, Grafana, Loki, Alertmanager | ⏳ |
| 3 | Inyector de caos: un fallo aleatorio al día, con registro | ⏳ |
| 4 | Runbooks: resolución manual y documentada de cada incidente | ⏳ |
| 5 | Agente IA en modo solo lectura: diagnóstico y aviso | ⏳ |
| 6 | Auto-remediación con lista cerrada de acciones | ⏳ |
| 7 | Métricas de resultado: aciertos del agente y tiempo de resolución | ⏳ |

## Decisiones de diseño

- **VM en lugar de arranque dual:** el homelab tiene que estar siempre encendido para que el caos y la monitorización funcionen, y el PC lo comparte con otro uso (juegos). La VM permite pausarla sin apagar Windows y ofrece instantáneas para volver atrás.
- **VirtualBox en lugar de Hyper-V:** con Hyper-V activado, Windows funciona siempre sobre el hipervisor, lo que afecta al rendimiento en juegos y a algunos anticheat.
- **k3s en lugar de Kubernetes completo:** misma API y conceptos, con una fracción del consumo de memoria (~1 GB en reposo).
- **Modelo de IA por API, no local:** con 16 GB de RAM compartidos no cabe un modelo útil junto al resto del stack.
- **El agente no ejecuta comandos libres:** solo puede elegir entre acciones predefinidas y probadas, con umbral de confianza, modo de prueba y registro de todo lo que hace.

## Estructura del repositorio

```
infra/        # configuración de la VM, k3s y Windows
apps/         # app de prueba (manifiestos de Kubernetes)
monitoring/   # configuración, paneles y reglas de alerta
chaos/        # scripts de fallos y programador
runbooks/     # un archivo por incidente conocido
agent/        # agente en Python
docs/         # registro de incidentes y documentación
```

## Incidentes

Todos los problemas reales encontrados durante el proyecto se documentan en [`docs/INCIDENTES.md`](docs/INCIDENTES.md) con el formato síntoma → diagnóstico → causa → solución → aprendizaje.

## Entorno

| Componente | Detalle |
|---|---|
| Host | Intel Core 6.ª gen (4 núcleos), 16 GB RAM, SSD 250 GB + HDD 1 TB |
| Hipervisor | VirtualBox 7.2 |
| VM | Ubuntu Server 26.04 LTS · 3 vCPU · 9 GB RAM · 80 GB |
| Kubernetes | k3s (nodo único) |
| Acceso | SSH con clave ed25519, sin contraseña, a través de Tailscale |
