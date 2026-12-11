# Meta Data Photo Editor

Aplicación de escritorio en Python para consultar y editar metadatos de imágenes JPG, JPEG, TIFF y PNG mediante una interfaz gráfica con Tkinter.

## Funcionalidades

- Consulta y edición de metadatos EXIF y campos de texto PNG.
- Edición de autoría, copyright y datos GPS según el formato.
- Guardado en un archivo nuevo o edición de archivos individuales y por lotes.

## Requisitos

- Python 3.10 o superior con Tkinter.
- Pillow y piexif.

## Instalación y ejecución (Windows / PowerShell)

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python metadata_editor.py
```

Si la política de PowerShell impide activar el entorno, puede ejecutarse directamente su intérprete:

```powershell
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe metadata_editor.py
```

## Consideraciones

El entorno virtual no se incluye en Git. El archivo `requirements.txt` declara las dependencias directas; para reproducir exactamente un entorno probado, se pueden registrar las versiones instaladas mediante `python -m pip freeze > requirements.txt` desde un entorno exclusivo del proyecto.

El código original también intenta instalar dependencias faltantes al arrancar. Se recomienda instalarlas explícitamente dentro del entorno virtual antes de ejecutar la aplicación.

Utilizar copias de las imágenes al editar sus metadatos. El programa puede sobrescribir archivos y recomprimir imágenes JPEG. Los campos de ejemplo deben limpiarse antes de guardar para evitar incorporarlos por error. La interfaz menciona IPTC/XMP, pero el código no implementa su edición específica. No se incluyen fotografías ni credenciales en el repositorio.
