# resumidorApuntesIA

Cuaderno de lectura y repaso para convertir apuntes, temarios y documentos en guias de estudio estructuradas, fieles al texto original y guardadas en local.

## Que incluye
- Cuaderno de estudio: pegado de texto, carga de archivos (.txt, .md, .pdf y .docx), modo claro/oscuro y exportacion a Markdown o portapapeles.
- Organizacion por apartados: vision general, resumen por apartados con contexto, glosario de conceptos clave, esquema visual (flujo y tabla comparativa), puntos de repaso y preguntas de autoevaluacion desplegables.
- Persistencia local: backend en FastAPI con SQLite (backend/guides.db), filtro de busqueda y borrado de guias guardadas.
- Sintesis con respaldo: utiliza Gemini (GEMINI_API_KEY en backend/.env) cuando esta configurada y recurre a un procesamiento local fiel al texto cuando no hay clave disponible.

## Puesta en marcha en local
1. Instala las dependencias del backend:
   cd backend
   python -m pip install --upgrade -r requirements.txt

2. Arranca el servidor API:
   python -m uvicorn main:app --reload --port 8000

3. Abre index.html en tu navegador.
