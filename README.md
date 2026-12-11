# MintDownloader 1.9.1 (candidata)

Aplicación gráfica ligera para Linux que utiliza [yt-dlp](https://github.com/yt-dlp/yt-dlp) para gestionar descargas de vídeo y audio.

## Funciones

- Descargas individuales y listas completas.
- Cola secuencial: añadir, quitar, vaciar e iniciar.
- Descarga de vídeo y extracción de audio MP3.
- Calidad seleccionable, con 480p como valor predeterminado.
- Perfiles Adaptativo, Compatibilidad y Original.
- Carpeta de destino configurable.
- Historial de descargas.
- Cancelación de la descarga actual y de la cola pendiente.

## Requisitos

- Linux con Python 3 y Tkinter.
- `yt-dlp` instalado y disponible en `PATH` o en `/usr/local/bin`.
- `ffmpeg` para extraer y convertir audio a MP3.
- Para YouTube, MintDownloader intenta detectar Chrome, Chromium, Brave o Firefox para usar cookies locales cuando están disponibles; Deno y los componentes EJS pueden ser necesarios para resolver desafíos de YouTube.

## Instalación

1. Descarga el archivo ZIP de la versión 1.9 y extráelo completo.
2. Abre la carpeta extraída.
3. Ejecuta `instalar_mintdownloader_1_9.sh`.
4. Sigue las instrucciones de la terminal.
5. Abre MintDownloader desde el menú de aplicaciones o el escritorio.

El instalador guarda copias de respaldo de los archivos de aplicación y acceso directo existentes. La configuración y el historial se conservan.

## Dependencia principal

MintDownloader es una interfaz gráfica para `yt-dlp`; no incluye ni sustituye ese proyecto. Consulta sus términos y documentación en el repositorio oficial: https://github.com/yt-dlp/yt-dlp.

## Uso responsable

Las descargas dependen del sitio, la conexión y las restricciones del proveedor. Utiliza la aplicación respetando los derechos de autor, las leyes aplicables y las condiciones de cada plataforma.

## Estado

Versión: **1.9.1 (candidata, en pruebas)**  
Plataforma de esta publicación: **Linux**

## Licencia

La licencia de MintDownloader todavía no está especificada. No se debe asumir que el código puede redistribuirse, modificarse o reutilizarse bajo una licencia de software libre hasta que el autor elija y añada una licencia explícita.
