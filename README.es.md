# Agente de cribado clínico: paciente ↔ ensayo clínico

🇬🇧 [Read in English](README.md)

Somos Abel, Guilherme, Santi y Uvén, y esto es lo que hicimos para el reto **UAB THE HACK! × Deloitte** (mayo de 2026): un agente de IA que cruza el perfil de un paciente con ensayos clínicos abiertos.

Le das el texto de un paciente. El agente busca ensayos en [ClinicalTrials.gov](https://clinicaltrials.gov), revisa cada criterio de elegibilidad y dice si el paciente lo cumple, no lo cumple o si falta información. En ese último caso escribe la pregunta que habría que hacerle al paciente. Al final ordena los ensayos y genera un dosier en Markdown por paciente.

🎬 Puedes ver el agente funcionando en el [vídeo de demostración](VideoDemostration.mp4).

---

## Cómo funciona

Es un grafo de **LangGraph** lineal con tres nodos. Las salidas del modelo se validan con **Pydantic**.

```
perfil del paciente (texto TREC)
        │
        ▼
[1] structure_patient    → perfil estructurado (edad, sexo, enfermedades, mediciones...)
        │                  si el LLM falla o tarda demasiado, seguimos con el texto original
        ▼
[2] retrieve_trials      → condición principal + 1 término MeSH → API de ClinicalTrials.gov
        │                  si salen menos de 3 ensayos, rellenamos con la búsqueda general
        │                  (sin repetir NCT IDs)
        ▼
[3] evaluate_eligibility → el LLM evalúa cada criterio razonando paso a paso;
                           Python calcula la elegibilidad y el score, y ordena el ranking
```

### Decisiones que tomamos (y por qué)

- **El LLM solo evalúa criterios.** Al principio le dejábamos calcular también el ranking, pero con un modelo pequeño salía distinto cada vez. Ahora la elegibilidad y el score se calculan en Python y siguen siempre la misma lógica.
- **Elegibilidad:** un solo `not_met` y el ensayo pasa a `No Elegible`. Si ningún criterio se cumple pero hay alguno sin información, es `Posible`. En cualquier otro caso es `Elegible`.
- **Score:** `(met + 0,5 · not_enough_info) / total de criterios`. Ordenamos primero por estado (`Elegible` > `Posible` > `No Elegible`) y luego por score.
- **La pregunta clínica es obligatoria** en el esquema (`missing_clinical_question`, con `"N/A"` si no aplica). Cuando era un campo opcional, el modelo se olvidaba de formularla casi siempre.
- **El criterio se copia sin traducir** (`criterion_text`). Al principio el modelo lo traducía al español y se liaba, así que ahora el prompt lo prohíbe expresamente.
- **Checkpoints:** el JSON de resultados se guarda después de cada paciente. Si paramos la ejecución, al relanzar continúa por el siguiente.
- **La salida está en español.** Le pedimos al modelo que responda en español, así que los dosieres y el JSON usan palabras en español (por ejemplo `Elegible`, `Posible`, `No Elegible`).

## Cosas que nos pasaron por el camino

- **Probamos varios modelos antes de quedarnos con uno local.** Empezamos con modelos en la nube (Groq y Gemini), pasamos por Ollama y acabamos con LM Studio y un Llama 3.1 8B en local.
- **Las 10 reglas del prompt de evaluación no se escribieron de una vez.** Cada una es un parche a un error concreto que vimos: el modelo suponía que no tener una enfermedad era cumplir un criterio de inclusión, deducía que una patología "se parecía" a otra o predecía el futuro del paciente.
- **El paciente 15 nos bloqueó.** En el nodo 1 se quedaba en bucle estructurando el perfil. Pusimos `timeout` y `max_retries` y, si falla, el agente sigue con el texto original.
- **Evaluar todos los criterios tardaba unos 10 minutos por paciente.** Con 40 pacientes eran horas, así que recortamos los criterios de cada ensayo a 1000 caracteres. Es un compromiso: vamos más rápido, pero no vemos el criterio completo.
- **El principio de "presunción de cumplimiento"** (regla 5) está pensado para criterios administrativos como firmar el consentimiento o asistir a las citas. El modelo pequeño tiende a ampliarlo y marca `met` cosas que no debería.

## Cómo ejecutarlo

Necesitas Python 3 reciente (lo probamos con 3.13), [LM Studio](https://lmstudio.ai) y conexión a internet para la API de ClinicalTrials.gov.

```bash
python -m venv venv
source venv/bin/activate          # en Windows: venv\Scripts\activate
pip install -r requirements.txt
```

Después, en LM Studio, carga **Llama 3.1 8B Instruct (Q6_K)** y arranca el servidor local en el puerto 1234. `main.py` apunta a `http://localhost:1234/v1` y usa el modelo que esté cargado en ese momento.

> **Sobre el nombre del modelo:** `main.py` usa `model="local-model"`, que las versiones antiguas de LM Studio aceptaban para cualquier modelo cargado. Las nuevas lo rechazan con `Invalid model identifier`. Si te sale ese error, copia el identificador de LM Studio (pestaña Developer, "API Model Identifier", por ejemplo `meta-llama-3.1-8b-instruct`) y ponlo en la línea `model=` de `main.py`. Ojo: si todas las llamadas fallan, `main.py` guarda igualmente al paciente sin resultados y en la siguiente ejecución lo salta, así que borra `results_mejorado.json` antes de volver a probar.

> **Si te sale `Request timed out`:** cada llamada al modelo tiene un límite de 150 segundos (`timeout=150.0` en `main.py`). En un ordenador lento puede no bastar. En una prueba posterior, el modelo escribía unos 6 tokens por segundo con salida estructurada, y evaluar un solo ensayo necesitaba más de 150 segundos. Puedes subir el `timeout`, o usar un recorte menor que 1000 caracteres en el paso de evaluación para que las respuestas sean más cortas. Para una prueba rápida, para el programa con `Ctrl + C` después del primer paciente.

Cuando esté listo:

```bash
python main.py
```

Esto procesa los 40 pacientes de `topics2023.xml` y genera `results_mejorado.json` y un `dosier_paciente_<id>.md` por paciente.

Tarda **horas**. Puedes parar con `Ctrl + C` y retomar después, porque `main.py` continúa desde el último paciente guardado. Para empezar de cero, borra `results_mejorado.json`.

Nuestras predicciones entregadas están en [`resultados/`](resultados/) y sus dosieres en [`dosiers/`](dosiers/). No están en la raíz a propósito, para que `main.py` no las tome como progreso ya hecho.

> **Si lo reproduces:** no vas a obtener exactamente lo mismo. El código actual recorta los criterios de **todos** los pacientes. Por lo que se ve en los datos, los pacientes 1–14 se procesaron antes de añadir ese recorte y tienen de media ≈ 14,5 criterios por ensayo, frente a ≈ 8,7 en los pacientes 15–40. No lo anotamos en su momento, así que esto es una deducción. Además, el LLM y la API de ClinicalTrials.gov cambian con el tiempo.

## Estructura

```
├── main.py              # grafo LangGraph, nodos, dosier y bucle principal
├── models.py            # esquemas Pydantic y estado del grafo
├── herramientas.py      # cliente de ClinicalTrials.gov y lector del XML de TREC
├── evaluate.py          # autoevaluación contra TREC
├── topics2023.xml       # 40 pacientes de TREC Clinical Trials 2023
├── qrels2023.txt        # juicios de relevancia de TREC 2023 (para evaluate.py)
├── requirements.txt
├── LICENSE
├── VideoDemostration.mp4  # vídeo de demostración del agente
├── resultados/          # results_mejorado.json (40 pacientes)
└── dosiers/             # un dosier Markdown por paciente
```

## Resultados

Primero lo importante: **la recuperación y el ranking salieron muy mal**, y creemos saber por qué.

| Tarea | Métrica | Valor |
|---|---|---|
| T1 Retrieval | Recall@20 | 0,0068 |
| T2 Verificación | Micro-F1 | 0,4000 |
| T3 Ranking | NDCG@10 | 0,0153 |
| T4 Preguntas | Calidad de preguntas | 1,0000 |
| T5 Dosier | Completitud | 0,9750 |
| | **Score global** | **0,3727** |

`Score = 0,20·Recall@20 + 0,30·Micro-F1 + 0,25·NDCG@10 + 0,15·preguntas + 0,10·dosier`

En palabras simples: Recall@20 mide cuántos de los ensayos relevantes están en nuestro top 20. NDCG@10 mide lo bien ordenado que está nuestro top 10. Micro-F1 mide cuántas etiquetas de elegibilidad acertamos.

- **Recall@20 y NDCG@10 casi nulos.** Solo recuperamos 3 ensayos por paciente (por velocidad con un modelo local). Además consultamos la API en tiempo real, en 2026, mientras que los juicios de TREC son de 2023, así que apenas coinciden los ensayos.
- **El 0,40 de Micro-F1 son 2 aciertos de 5 pares**, porque solo 5 pares (paciente, ensayo) de los nuestros aparecen en los juicios de TREC. Con tan pocos datos no sacaríamos conclusiones.
- **T4 y T5 puntúan alto casi por construcción.** El esquema obliga a rellenar la pregunta y el dosier se genera siempre, así que ese 1,00 y ese 0,975 no dicen mucho sobre la calidad clínica. Más de la mitad del score global sale de ahí.

### Sobre `evaluate.py`

El script que usamos originalmente no lo conservamos, y el reto no daba un evaluador oficial. `evaluate.py` es una **reconstrucción** a partir de las fórmulas de las métricas y de los pesos del score, y con él obtenemos los valores de la tabla sobre nuestras predicciones. Hubo que tomar unas cuantas decisiones para que salieran los mismos números, y las explicamos en los comentarios del código: cómo promediar el Recall y el NDCG sobre los pacientes sin juicios (los topics 2, 11 y 40), y cómo convertir las etiquetas por ensayo de TREC en etiquetas de elegibilidad para el Micro-F1.

Los juicios de TREC (`qrels2023.txt`) son públicos y **los incluimos en este repositorio** para que puedas ejecutar la evaluación directamente. Los originales están en <https://trec.nist.gov/data/trials/qrels2023.txt> (página del track: <https://trec.nist.gov/data/trials2023.html>). Ejecuta:

```bash
python evaluate.py --results resultados/results_mejorado.json --qrels qrels2023.txt
```

## Limitaciones

- **Solo 3 ensayos por paciente** y solo los primeros 1000 caracteres de criterios en los pacientes 15–40. Un `Elegible` significa que pasó los criterios que llegamos a evaluar, no todos.
- **Con ensayos muy cortos, un score puede salir inflado** (por ejemplo, 1 criterio cumplido de 1 es un 1,0).
- **El paciente 5 no tiene ningún ensayo** en la ejecución entregada, y no hemos averiguado por qué. Su dosier solo dice que no hay resultados.
- **El modelo es pequeño** y a veces se pasa de listo con los criterios administrativos, como contamos arriba.
- **Micro-F1:** TREC solo da una etiqueta por ensayo, no por criterio, así que `evaluate.py` lo calcula por pares (paciente, ensayo) y no criterio a criterio.

## Qué haríamos con más tiempo

- Recuperar bastantes más de 3 ensayos y reordenarlos después, que es lo que más ayudaría al Recall y al NDCG.
- Evaluar los criterios completos de cada ensayo, sin recorte, con un modelo más rápido o más grande.
- Medir la evaluación **por criterio** con anotaciones propias, en lugar de depender de etiquetas por ensayo.
- Fijar las versiones en `requirements.txt` y añadir tests.

## Licencia

El código de este repositorio se publica bajo la licencia [MIT](LICENSE).

Los datos de TREC (`topics2023.xml` y los juicios `qrels2023.txt`) pertenecen al track TREC Clinical Trials 2023 y **no están cubiertos por esta licencia**. Los incluimos aquí solo para poder reproducir la evaluación; consulta la [página del track](https://trec.nist.gov/data/trials2023.html) para sus condiciones de uso.
