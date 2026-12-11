# Clinical screening agent: matching patients to clinical trials

🇪🇸 [Leer en español](README.es.md)

We are Abel, Guilherme, Santi and Uvén. This is our project for the **UAB THE HACK! × Deloitte** challenge (May 2026): an AI agent that matches a patient with open clinical trials.

You give the agent the text of a patient's profile. It searches for trials on [ClinicalTrials.gov](https://clinicaltrials.gov), checks each eligibility criterion, and says if the patient meets it, does not meet it, or if there is not enough information. In that last case, the agent writes the question we would need to ask the patient. At the end, it ranks the trials and creates a Markdown dossier for each patient.

🎬 You can see the agent running in the [demo video](VideoDemostration.mp4).

---

## How it works

The agent is a simple **LangGraph** workflow with three steps. We use **Pydantic** to check that the model's answers have the format we expect.

```
patient profile (TREC text)
        │
        ▼
[1] structure_patient    → clean profile (age, sex, conditions, measurements...)
        │                  if the model fails or takes too long, we keep the original text
        ▼
[2] retrieve_trials      → main condition + 1 MeSH term → ClinicalTrials.gov API
        │                  if we get fewer than 3 trials, we fill the list with a
        │                  more general search (no repeated NCT IDs)
        ▼
[3] evaluate_eligibility → the model checks each criterion, thinking step by step;
                           Python decides the eligibility, calculates the score
                           and sorts the ranking
```

### Decisions we made (and why)

- **The model only checks criteria.** At the start, we also asked it to build the ranking, but a small model gave different results every time. Now Python calculates eligibility and score, so the logic is always the same.
- **Eligibility:** one single `not_met` makes the trial `No Elegible` (not eligible). If no criterion is met but some have no information, the trial is `Posible` (possible). In all other cases, it is `Elegible` (eligible).
- **Score:** `(met + 0.5 · not_enough_info) / total criteria`. We sort first by status (`Elegible` > `Posible` > `No Elegible`) and then by score.
- **The clinical question is required** in the schema (`missing_clinical_question`, with `"N/A"` when it does not apply). When this field was optional, the model forgot to write the question almost every time.
- **The criterion is copied without translation** (`criterion_text`). At first, the model translated it into Spanish and got confused, so now the prompt clearly forbids it.
- **Checkpoints:** the results file is saved after every patient. If we stop the run, it continues with the next patient when we start it again.
- **The output is in Spanish.** We asked the model to answer in Spanish, so the dossiers and the JSON use Spanish words (for example `Elegible`, `Posible`, `No Elegible`).

## Things that happened along the way

- **We tried several models before choosing a local one.** We started with cloud models (Groq and Gemini), then used Ollama, and finally chose LM Studio with a Llama 3.1 8B model running on our own computers.
- **The 10 rules in the evaluation prompt were not written all at once.** Each rule fixes a real mistake we saw. For example, the model thought that not having a disease meant meeting an inclusion criterion, it said that two different diseases were "the same", or it tried to predict the patient's future.
- **Patient 15 blocked us.** In step 1, the model stayed in a loop while structuring the profile. We added a `timeout` and `max_retries`. Now, if it fails, the agent continues with the original text.
- **Checking all the criteria took about 10 minutes per patient.** With 40 patients, that is hours, so we cut the criteria of each trial to 1000 characters. It is a trade-off: it is faster, but the model does not see the full criteria.
- **The "presumption of compliance" rule** (rule 5) is for administrative criteria, like signing the consent form or going to appointments. The small model tends to use it too much and marks things as `met` when it should not.

## How to run it

You need a recent Python 3 (we tested with 3.13), [LM Studio](https://lmstudio.ai), and an internet connection for the ClinicalTrials.gov API.

```bash
python -m venv venv
source venv/bin/activate          # on Windows: venv\Scripts\activate
pip install -r requirements.txt
```

Then, in LM Studio, load **Llama 3.1 8B Instruct (Q6_K)** and start the local server on port 1234. `main.py` connects to `http://localhost:1234/v1` and uses the model that is loaded at that moment.

> **About the model name:** `main.py` uses `model="local-model"`, which older versions of LM Studio accepted for any loaded model. Newer versions reject it with `Invalid model identifier`. If you see that error, copy the identifier from LM Studio (Developer tab, "API Model Identifier", for example `meta-llama-3.1-8b-instruct`) and put it in the `model=` line of `main.py`. Be careful: when every call fails, `main.py` still saves the patient with no results and the next run skips it, so delete `results_mejorado.json` before trying again.

> **If you see `Request timed out`:** every call to the model has a limit of 150 seconds (`timeout=150.0` in `main.py`). On a slow computer this may not be enough. In a later test, the model wrote about 6 tokens per second with structured output, and evaluating one trial needed more than 150 seconds. You can raise `timeout`, or use a shorter cut than 1000 characters in the evaluation step so the answers are shorter. For a quick test, stop the program with `Ctrl + C` after the first patient.

When the server is ready:

```bash
python main.py
```

This processes the 40 patients in `topics2023.xml` and creates `results_mejorado.json` and one `dosier_paciente_<id>.md` file per patient.

It takes **hours**. You can stop it with `Ctrl + C` and continue later, because `main.py` restarts from the last saved patient. To start from zero, delete `results_mejorado.json`.

Our submitted predictions are in [`resultados/`](resultados/) and their dossiers are in [`dosiers/`](dosiers/). They are not in the main folder on purpose, so `main.py` does not think the work is already done.

> **If you reproduce it:** you will not get exactly the same results. The current code cuts the criteria of **all** patients. From the data, it looks like patients 1–14 were processed before we added this cut: they have about 14.5 criteria per trial on average, against about 8.7 for patients 15–40. We did not write it down at the time, so this is our own deduction. Also, the model and the ClinicalTrials.gov API change over time.

## Project structure

```
├── main.py              # LangGraph workflow, steps, dossier and main loop
├── models.py            # Pydantic schemas and workflow state
├── herramientas.py      # ClinicalTrials.gov client and TREC XML reader
├── evaluate.py          # self-evaluation against TREC
├── topics2023.xml       # 40 patients from TREC Clinical Trials 2023
├── qrels2023.txt        # TREC 2023 relevance judgments (used by evaluate.py)
├── requirements.txt
├── LICENSE
├── VideoDemostration.mp4  # demo video of the agent running
├── resultados/          # results_mejorado.json (40 patients)
└── dosiers/             # one Markdown dossier per patient
```

## Results

The most important thing first: **retrieval and ranking went very badly**, and we think we know why.

| Task | Metric | Value |
|---|---|---|
| T1 Retrieval | Recall@20 | 0.0068 |
| T2 Verification | Micro-F1 | 0.4000 |
| T3 Ranking | NDCG@10 | 0.0153 |
| T4 Questions | Question quality | 1.0000 |
| T5 Dossier | Completeness | 0.9750 |
| | **Overall score** | **0.3727** |

`Score = 0.20·Recall@20 + 0.30·Micro-F1 + 0.25·NDCG@10 + 0.15·questions + 0.10·dossier`

In simple words: Recall@20 measures how many of the relevant trials are in our top 20. NDCG@10 measures how good the order of our top 10 is. Micro-F1 measures how many eligibility labels we got right.

- **Recall@20 and NDCG@10 are almost zero.** We only retrieve 3 trials per patient (to be faster with a local model). Also, we ask the API in real time, in 2026, but the TREC judgments are from 2023, so very few trials match.
- **The 0.40 Micro-F1 is 2 correct answers out of 5 pairs**, because only 5 of our (patient, trial) pairs appear in the TREC judgments. With so little data, we would not draw conclusions.
- **T4 and T5 get a high score almost by design.** The schema forces the model to fill in the question, and the dossier is always generated, so a 1.00 and a 0.975 do not say much about the clinical quality. More than half of the overall score comes from them.

### About `evaluate.py`

We did not keep the script we used originally, and the challenge did not give an official evaluator. `evaluate.py` is a **reconstruction** based on the formulas of the metrics and the weights of the score, and it gives the values in the table on our predictions. We had to make a few decisions to get the same numbers, and we explain them in the comments of the code: how to average Recall and NDCG for patients without judgments (topics 2, 11 and 40), and how to turn the TREC labels per trial into eligibility labels for the Micro-F1.

The TREC judgments (`qrels2023.txt`) are public and **we include them in this repository** so you can run the evaluation directly. The originals are at <https://trec.nist.gov/data/trials/qrels2023.txt> (track page: <https://trec.nist.gov/data/trials2023.html>). Run:

```bash
python evaluate.py --results resultados/results_mejorado.json --qrels qrels2023.txt
```

## Limitations

- **Only 3 trials per patient**, and only the first 1000 characters of the criteria for patients 15–40. An `Elegible` result means the patient passed the criteria we were able to check, not all of them.
- **With very short trials, a score can be too high** (for example, 1 criterion met out of 1 gives 1.0).
- **Patient 5 has no trials** in the submitted run, and we have not found out why. Their dossier only says that there are no results.
- **The model is small**, and sometimes it is too optimistic with administrative criteria, as we explained above.
- **Micro-F1:** TREC only gives one label per trial, not one per criterion, so `evaluate.py` calculates it per (patient, trial) pair and not criterion by criterion.

## What we would do with more time

- Retrieve many more than 3 trials and re-rank them afterwards. This would help Recall and NDCG the most.
- Check the full criteria of each trial, with no cut, using a faster or bigger model.
- Measure the evaluation **per criterion** with our own annotations, instead of relying on labels per trial.
- Pin the versions in `requirements.txt` and add tests.

## License

The code in this repository is released under the [MIT License](LICENSE).

The TREC data (`topics2023.xml` and the judgments `qrels2023.txt`) belongs to the TREC Clinical Trials 2023 track and is **not covered by this license**. We include them here only to make the evaluation reproducible; see the [track page](https://trec.nist.gov/data/trials2023.html) for their terms of use.
