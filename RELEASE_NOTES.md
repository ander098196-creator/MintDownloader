# MintDownloader 1.9.1 — Linux (candidata)

Primera publicación preparada para distribución pública.

## Incluye
- Interfaz gráfica para yt-dlp.
- Descargas individuales y listas completas mediante cola secuencial.
- Vídeo y audio MP3.
- Selección de calidad con 480p predeterminada.
- Perfiles Adaptativo, Compatibilidad y Original.
- Carpeta de destino configurable e historial.
- Cancelación de la descarga y de la cola pendiente.
- Instalador para Linux con icono, lanzador y acceso desde el menú y escritorio.

## Requisitos
Python 3, Tkinter y yt-dlp instalados en el sistema. Algunas descargas de YouTube pueden requerir Firefox y Deno según la configuración de yt-dlp.

## Instalación
Descarga el paquete ZIP de MintDownloader 1.9, extráelo y ejecuta `instalar_mintdownloader_1_9.sh`.


## Correcciones candidatas 1.9.1
- Soluciona el orden de inicialización al recuperar la calidad guardada.
- Recupera preferencias predeterminadas si el archivo de ajustes no se puede interpretar.
- Detecta navegadores instalados para intentar usar sus cookies locales en YouTube.
- Evita registrar una descarga cancelada como completada por una carrera de finalización.
- Incluye icono SVG y comprobaciones automáticas de sintaxis.
- Requiere ffmpeg para la extracción de MP3.
