import threading 
import requests 
import time 
from annot.models import BlastTask 
import logging

logger = logging.getLogger(__name__)

BLAST_URL = "https://blast.ncbi.nlm.nih.gov/Blast.cgi"


def run_blast_task(task_id,sequence,database,program):
    """
    Fonction qui exécute BLAST en arrière plan et met à jour le résulat de la tâche
    """

    task = BlastTask.objects.get(id=task_id)
    task.status = 'RUNNING'
    task.save()
    logger.info(f"Task {task_id} is running.")

    try:
        # soumission de la requête Blast 
        params = {
            "CMD" : "Put",
            "PROGRAM" : program,
            "DATABASE": database,
            "QUERY": sequence
        }
        response = requests.post(BLAST_URL,data=params)


        if response.status_code == 200:
            rid = response.text.split("RID = ")[1].split("\n")[0].strip()
            logger.info(f"Task {task_id} submitted with RID {rid}.")

            timeout = 600 
            start_time = time.time()

            # Attente des résultats 
            while time.time() - start_time < timeout:
                if check_blast_status(rid):
                    results = get_blast_results(rid)
                    task.result = results
                    task.status = 'SUCCESS'
                    task.save()
                    logger.info(f"Task {task_id} completed successfully.")
                    break
                time.sleep(5) #rafraichit toutes les 10sec 
            
            else:
                task.status = 'TIMEOUT'
                task.save()
                logger.warning(f"Task {task_id} timed out.")
        else:
            task.status = 'FAILED'
            task.result = response.text
            task.save()
            logger.error(f"Task {task_id} failed with response: {response.text}")
    except Exception as e:
        task.status = 'FAILED'
        task.result = str(e)
        task.save()
        logger.exception(f"Task {task_id} failed with exception: {e}")

def check_blast_status(rid):
    params = {"CMD": "Get", "RID": rid, "FORMAT_OBJECT": "SearchInfo"}
    response = requests.get(BLAST_URL, params=params)
    return "Status=READY" in response.text and "ThereAreHits=yes" in response.text

def get_blast_results(rid):
    params = {"CMD": "Get", "RID": rid, "FORMAT_TYPE": "Text"}
    response = requests.get(BLAST_URL, params=params)

    print("Réponse brute de l'API:",response.text)

    return response.text