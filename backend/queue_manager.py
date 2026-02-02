import queue
import threading

download_queue = queue.Queue()

def worker():
    while True:
        task = download_queue.get()
        if task is None:
            break
        task()
        download_queue.task_done()

threading.Thread(target=worker, daemon=True).start()
