#Grupo formado por: Abel, Guilherme, Santi y Uven


#··························
#AUTOEVALUACIÓN CONTRA TREC
#··························

#OJO: el evaluate.py original con el que sacamos los números de la memoria no lo conservamos
#y el reto no daba ningún evaluador oficial, así que este lo hemos reconstruido a partir de las
#fórmulas de la presentación. Con nuestros resultados da los mismos valores que la memoria.
#Para que cuadrara tuvimos que deducir cómo se calculaban algunas cosas, está explicado en cada parte.

import argparse
import json
import math

#Los pesos del score del reto
PESOS = {"T1": 0.20,"T2": 0.30,"T3": 0.25,"T4": 0.15,"T5": 0.10}



#Tarea 1: Recall@20
def recall_at_20(ranking,qrel):
    relevantes = [nct for nct,rel in qrel.items() if rel > 0]

    if len(relevantes) == 0:
        return 0.0


    #Cuántos relevantes (rel > 0) hemos metido en el top 20
    encontrados = sum(1 for nct in ranking[:20] if qrel.get(nct,0) > 0)

    #Si hay más de 20 relevantes dividimos entre 20, que es lo máximo que cabe en el top
    return encontrados / min(len(relevantes),20)


#Tarea 3: NDCG@10
def ndcg_at_10(ranking,qrel):

    #La ganancia es la rel tal cual (0, 1 o 2), sin ninguna fórmula rara
    dcg = 0.0
    for i,nct in enumerate(ranking[:10]):
        dcg += qrel.get(nct,0) / math.log2(i+2)


    #El ranking ideal sería poner primero los que tienen más rel
    ideal = sorted(qrel.values(),reverse=True)[:10]
    idcg = 0.0
    for i,rel in enumerate(ideal):
        idcg += rel / math.log2(i+2)

    if idcg == 0:
        return 0.0

    return dcg / idcg


#Tarea 2: Micro-F1 de la elegibilidad
def micro_f1(resultados,qrels):

    #TREC solo da una etiqueta por ensayo, no por criterio, así que no podemos comparar criterio a criterio.
    #Lo que hacemos es mirar los pares (paciente, ensayo) que salen en los qrels con rel > 0
    #y decir que rel 2 = Elegible y rel 1 = No Elegible (excluido).
    #Del lado nuestro solo el estado "Elegible" cuenta como positivo, "Posible" y "No Elegible" son no elegible.
    aciertos = 0
    total = 0

    for pid,ensayos in resultados.items():
        for e in ensayos:
            rel = qrels.get(pid,{}).get(e["nct_id"])

            #Si el ensayo no está en los qrels (o es rel 0) no tenemos con qué compararlo
            if rel is None or rel == 0:
                continue

            real = "Elegible" if rel == 2 else "No Elegible"
            pred = "Elegible" if e["is_eligible"] == "Elegible" else "No Elegible"

            total += 1
            if real == pred:
                aciertos += 1

    #Al haber una sola etiqueta por par, micro-F1 y accuracy salen igual (ej: 2 aciertos de 5 pares = 0.40)
    return (aciertos / total if total else 0.0),aciertos,total


#Tarea 4: Calidad de las preguntas
def calidad_preguntas(resultados):
    nei = 0
    validas = 0

    for ensayos in resultados.values():
        for e in ensayos:
            for d in e.get("detalles",[]):

                if d.get("estado") != "not_enough_info":
                    continue
                nei += 1

                #Contamos como válida si tiene más de 10 caracteres y no es "N/A".
                #Ojo que es una comprobación muy básica, no mide si la pregunta es buena de verdad
                pregunta = (d.get("pregunta_faltante") or "").strip()
                if len(pregunta) > 10 and pregunta.upper() != "N/A":
                    validas += 1

    return (validas / nei if nei else 0.0),validas,nei


#Tarea 5: Completitud del dosier
def completitud_dosier(resultados):
    campos = ("nct_id","is_eligible","score","detalles")
    completos = 0

    #Un paciente cuenta como completo si tiene al menos un ensayo y todos traen estos 4 campos.
    #El paciente 5 no recuperó ningún ensayo, por eso sale 39/40 = 0.975
    for ensayos in resultados.values():
        if len(ensayos) > 0 and all(all(c in e for c in campos) for e in ensayos):
            completos += 1

    return (completos / len(resultados) if resultados else 0.0),completos,len(resultados)



if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--results",default="results_mejorado.json")
    parser.add_argument("--qrels",default="qrels2023.txt")
    args = parser.parse_args()


    with open(args.results,encoding="utf-8") as f:
        resultados = json.load(f) #{id_paciente: [ensayos]}, ya vienen ordenados por ranking


    #Leemos los qrels de TREC. Cada línea es "topic iteración nct_id relevancia" --> {topic: {nct_id: rel}}
    qrels = {}
    with open(args.qrels,encoding="utf-8") as f:
        for linea in f:
            partes = linea.split()

            if len(partes) == 4:
                topic,_,nct_id,rel = partes
                if topic not in qrels:
                    qrels[topic] = {}
                qrels[topic][nct_id] = int(rel)


    #Recall y NDCG, paciente a paciente
    suma_recall = 0.0
    suma_ndcg = 0.0
    n_con_qrels = 0

    for pid,ensayos in resultados.items():

        if pid not in qrels: #TREC 2023 no trae juicios para los topics 2, 11 y 40
            continue

        ranking = [e["nct_id"] for e in ensayos]
        suma_recall += recall_at_20(ranking,qrels[pid])
        suma_ndcg += ndcg_at_10(ranking,qrels[pid])
        n_con_qrels += 1

    n_pacientes = len(resultados)


    #Aquí hay una cosa rara: el Recall lo dividimos solo entre los pacientes que tienen qrels,
    #pero el NDCG entre TODOS los pacientes (los que no tienen qrels cuentan como 0).
    #Lo sabemos, es raro, pero es la única forma que encontramos de que salgan los números de la memoria.
    recall = suma_recall / n_con_qrels if n_con_qrels else 0.0
    ndcg = suma_ndcg / n_pacientes if n_pacientes else 0.0

    #Por si acaso lo sacamos también con el mismo denominador que el Recall
    ndcg_solo_con_qrels = suma_ndcg / n_con_qrels if n_con_qrels else 0.0


    f1,f1_ok,f1_n = micro_f1(resultados,qrels)
    t4,t4_ok,t4_n = calidad_preguntas(resultados)
    t5,t5_ok,t5_n = completitud_dosier(resultados)

    valores = {"T1": recall,"T2": f1,"T3": ndcg,"T4": t4,"T5": t5}
    score = sum(PESOS[t] * v for t,v in valores.items())


    print(f"Pacientes: {n_pacientes} | con qrels: {n_con_qrels}\n")
    print(f"Recall@20 (T1)            {valores['T1']:.4f}")
    print(f"Micro-F1 (T2)             {valores['T2']:.4f}   ({f1_ok}/{f1_n} pares con GT coincidente)")
    print(f"NDCG@10 (T3)              {valores['T3']:.4f}")
    print(f"Calidad preguntas (T4)    {valores['T4']:.4f}   ({t4_ok}/{t4_n} criterios NEI con pregunta válida)")
    print(f"Completitud dosier (T5)   {valores['T5']:.4f}   ({t5_ok}/{t5_n} pacientes con dosier completo)")
    print(f"\nSCORE HACKATON            {score:.4f}")
    print(f"\n(NDCG@10 con el mismo denominador que el Recall, solo pacientes con qrels: {ndcg_solo_con_qrels:.4f})")
