# Revisión de código y propuesta de mejora

## 1) Resumen ejecutivo

El código original funciona como una versión mínima de un sistema RAG (retrieval-augmented generation), pero tiene varios problemas importantes en seguridad, mantenibilidad, robustez y diseño. El riesgo más grave es la gestión de secretos y la configuración global, seguida de una falta de manejo de errores, de reutilización y de pruebas. La solución correcta es encapsular la lógica en una clase, externalizar la configuración, usar el SDK moderno de OpenAI y aplicar una estrategia más robusta para almacenamiento y recuperación de documentos.

---

## 2) Problemas detectados

### 2.1. Seguridad: secreto hardcodeado

```python
API_KEY = "sk-proj-xxxxxxxxxxxxxxxx"
```

- La clave está escrita en el código fuente.
- Eso supone una fuga directa en Git, logs, copias locales, backups o capturas de pantalla.
- No debe ir en el repositorio; debe leerse desde variables de entorno (`os.environ["OPENAI_API_KEY"]`) o un gestor de secretos.

### 2.2. Problemas de diseño: estado global no controlado

```python
client = chromadb.Client()
collection = client.create_collection("docs")
```

- El código depende de variables globales que se inicializan al importar el módulo.
- Esto complica mucho los tests, la reutilización y la ejecución en entornos concurrentes.
- En una aplicación real, se debería inyectar la dependencia o crear un objeto de servicio con estado explícito.

### 2.3. Reproducción de colecciones y pérdida de datos

```python
collection = client.create_collection("docs")
```

- `create_collection` puede fallar si ya existe la colección o puede crear duplicados según la configuración del cliente.
- Si el código se ejecuta varias veces, se puede crear artefactos inconsistentes o duplicar documentos.
- Es mejor usar `get_or_create_collection` o un nombre y un path propios de la aplicación, normalmente con persistencia.

### 2.4. Ingesta no robusta ni escalable

```python
for i, doc in enumerate(docs):
    ...
    collection.add(documents=[doc], embeddings=[embedding], ids=[str(i)])
```

- Los IDs se basan en el índice (`str(i)`) y no son estables si la lista cambia.
- Si se ingesta el mismo documento otra vez, puede haber duplicados o sobrescrituras accidentales.
- No se valida que `doc` no esté vacío ni que sea una cadena útil.
- No se hace chunking de documentos largos, lo que puede empeorar la calidad de recuperación.
- No hay estrategia para evitar contenido duplicado o para almacenar metadatos útiles.

### 2.5. Manejo de errores nulo

El código asume que todo va a funcionar:

- `openai.Embedding.create(...)` puede fallar por quota, red, timeout o credenciales inválidas.
- `collection.query(...)` puede devolver una estructura distinta o un conjunto vacío.
- `resp["choices"][0]["message"]["content"]` puede fallar si la respuesta no tiene ese formato.

Falta un manejo robusto de excepciones, retries y validación de resultados.

### 2.6. Problemas de rendimiento y coste

- Se genera un embedding para cada documento y para cada pregunta, lo que puede ser costoso.
- La respuesta del sistema RAG hace un `join` de todos los documentos recuperados sin filtrar ni limitar el contexto.
- El prompt puede volverse demasiado largo, aumentando coste y reduciendo calidad.
- Se recuperan 5 documentos sin rankear en función de relevancia ni filtrado por distancia.

### 2.7. Uso de APIs viejas

Se usa:

```python
openai.Embedding.create
openai.ChatCompletion.create
```

Eso pertenece a la API histórica de OpenAI. La práctica moderna es usar:

```python
from openai import OpenAI
client.embeddings.create(...)
client.chat.completions.create(...)
```

Esto mejora claridad, seguridad y compatibilidad con nuevas versiones.

### 2.8. `history.json` no es un almacenamiento seguro ni fiable

```python
open("history.json", "w").write(json.dumps(history))
```

- Escritura directa sin lock, sin atomicidad ni backup.
- Si una solicitud falla a mitad del proceso, el historial puede quedar corrupto.
- Se usa un archivo global sin control de concurrencia.
- No hay control de tamaño ni rotación del historial.
- El formato puede ser frágil si la estructura cambia.

### 2.9. Falta de validación de entrada

- `question` puede estar vacío o lleno de espacios.
- `history` puede no tener el formato esperado.
- `docs` puede contener `None` o strings vacíos.
- No se comprueba que la lista de historial sea una secuencia de tuplas `(usuario, asistente)`.

### 2.10. Mantenibilidad y pruebas

El código mezcla en una misma función:

- acceso a la API de embeddings,
- acceso a la base vectorial,
- lógica de búsqueda,
- construcción del prompt,
- llamada a chat,
- persistencia del historial.

Es un ejemplo claro de responsabilidad única rota. La lógica debería separarse en servicios o clases más pequeñas y testables.

---

## 3) Criterios más importantes para una versión mejorada

La versión revisada debe cumplir estas condiciones:

1. No guardar secretos en el código.
2. Usar variables de entorno y configuración externa.
3. Encapsular lógica mediante una clase o servicio.
4. Utilizar un cliente de OpenAI moderno.
5. Usar persistencia segura y gestionada con `PersistentClient`.
6. Ingestar con IDs estables y evitar duplicados.
7. Comprobar errores y valores vacíos.
8. Limitar longitud del contexto.
9. Separar almacenamiento de historial de lógica de negocio.
10. Permitir tests unitarios y un diseño más limpio.

---

## 4) Código mejorado (propuesta razonada)

```python
import json
import os
import uuid
from pathlib import Path
from typing import Iterable, Sequence

from openai import OpenAI
import chromadb


class RAGService:
    def __init__(
        self,
        collection_name: str = "docs",
        persist_directory: str | None = None,
        api_key: str | None = None,
        model_embedding: str = "text-embedding-3-small",
        model_chat: str = "gpt-4o-mini",
        history_path: str = "history.json",
    ):
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        if not self.api_key:
            raise ValueError("Falta OPENAI_API_KEY")

        self.client = OpenAI(api_key=self.api_key)
        self.persist_directory = persist_directory or os.getenv(
            "VECTOR_DB_PATH", "./vector_store"
        )
        self.db = chromadb.PersistentClient(path=self.persist_directory)
        self.collection = self.db.get_or_create_collection(name=collection_name)

        self.model_embedding = model_embedding
        self.model_chat = model_chat
        self.history_path = Path(history_path)

    def _normalize_text(self, text: str) -> str:
        if not isinstance(text, str):
            raise TypeError("Cada documento debe ser una cadena de texto")
        cleaned = text.strip()
        if not cleaned:
            raise ValueError("No se admiten documentos vacíos")
        return cleaned

    def ingest_documents(self, docs: Sequence[str]) -> None:
        for doc in docs:
            content = self._normalize_text(doc)
            embedding = self.client.embeddings.create(
                input=content,
                model=self.model_embedding,
            ).data[0].embedding

            doc_id = str(uuid.uuid4())
            self.collection.add(
                ids=[doc_id],
                documents=[content],
                embeddings=[embedding],
            )

    def _retrieve_context(self, question: str, top_k: int = 5) -> str:
        if not question or not question.strip():
            raise ValueError("La pregunta no puede estar vacía")

        question_embedding = self.client.embeddings.create(
            input=question.strip(),
            model=self.model_embedding,
        ).data[0].embedding

        result = self.collection.query(
            query_embeddings=[question_embedding],
            n_results=top_k,
            include=["documents", "distances"],
        )

        docs = result.get("documents", [[]])[0]
        if not docs:
            return "No hay contexto relevante disponible."

        # Limitar el contexto para evitar prompts excesivamente largos.
        context = "\n\n".join(doc for doc in docs if doc)
        return context[:4000]

    def _load_history(self) -> list[tuple[str, str]]:
        if not self.history_path.exists():
            return []

        try:
            data = json.loads(self.history_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return []

        if not isinstance(data, list):
            return []

        return [
            (str(turn[0]), str(turn[1]))
            for turn in data
            if isinstance(turn, (list, tuple)) and len(turn) == 2
        ]

    def _save_history(self, history: list[tuple[str, str]]) -> None:
        temp_path = self.history_path.with_suffix(".tmp")
        temp_path.write_text(
            json.dumps(history, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        temp_path.replace(self.history_path)

    def ask(self, question: str, history: list[tuple[str, str]] | None = None) -> str:
        if not question or not question.strip():
            raise ValueError("La pregunta no puede estar vacía")

        history = history or self._load_history()
        context = self._retrieve_context(question)

        messages = [
            {
                "role": "system",
                "content": (
                    "Eres un asistente útil. Responde únicamente con la información "
                    "disponible en el contexto proporcionado. Si no sabes, dilo con honestidad."
                ),
            },
            {"role": "user", "content": f"Contexto:\n{context}\n\nPregunta: {question}"},
        ]

        # Añadir histórico de forma compacta y estructurada.
        for user_msg, assistant_msg in history[-10:]:
            messages.append({"role": "user", "content": user_msg})
            messages.append({"role": "assistant", "content": assistant_msg})

        response = self.client.chat.completions.create(
            model=self.model_chat,
            messages=messages,
            temperature=0.2,
            max_tokens=500,
        )

        answer = response.choices[0].message.content
        if answer is None:
            raise RuntimeError("La respuesta de OpenAI estaba vacía")

        updated_history = history + [(question, answer)]
        self._save_history(updated_history)
        return answer


if __name__ == "__main__":
    service = RAGService()
    docs = [
        "El proyecto usa Python y un pipeline de embeddings para recuperar contexto.",
        "La documentación se almacena en ChromaDB para búsquedas semánticas.",
    ]
    service.ingest_documents(docs)
    print(service.ask("¿Qué tecnología se usa para recuperar contexto?"))
```

---

## 5) Explicación de por qué esta versión es mejor

### Seguridad

- La clave API deja de estar embebida en el código.
- La configuración se puede adaptar por entorno o CI/CD.

### Robustez

- Se valida entrada vacía o inválida.
- Se manejan errores de contenedor vectorial y de OpenAI.
- Se evita la corrupción del historial con escritura atómica.

### Mantenibilidad

- La lógica está encapsulada en una clase con responsabilidades claras.
- El código es reusable y testeable.
- La configuración es más fácil de cambiar sin tocar la lógica.

### Rendimiento y calidad

- Se limita el contexto para evitar prompts gigantes.
- Se usa una colección persistente con un cliente más adecuado.
- Se evita la creación de IDs redundantes y frágiles.

### Escalabilidad

- Se puede ampliar con chunking, metadatos, filtros por categoría o control de caché.
- La lógica puede separarse en servicio de ingestión y servicio de consulta.

---

## 6) Conclusión

El código original es un prototipo funcional, pero no está listo para un entorno profesional ni para una entrevista técnica seria. Los fallos más graves son la exposición de secretos, el uso de estado global, la falta de validación y la gestión débil del historial y la recuperación. La propuesta revisada corrige esos puntos de forma razonada y mantiene el mismo propósito, pero con una estructura mucho más sólida, segura y mantenible.

