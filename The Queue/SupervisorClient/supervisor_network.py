import zmq
from threading import Thread, Lock
import threading
import time
import uuid
import json
 
class Supervisor_Network:
    def __init__(self, name):
        self.context = zmq.Context()
        self.socketsub = None 
        self.socketreq = None
        self.sockethb = None 
        self.id = str(uuid.uuid4())
        self._running = True
        self.name = name
        self.gui_callback = None
        self.req_lock = threading.Lock()
        self.hb_lock = threading.Lock()
 
    def connect(self, host, sub_port, req_port):
        self.socketsub = self.context.socket(zmq.SUB)
        self.socketsub.connect(f"tcp://{host}:{sub_port}")
        self.socketsub.setsockopt_string(zmq.SUBSCRIBE, "")
 
        self.socketreq = self.context.socket(zmq.REQ)
        self.socketreq.connect(f"tcp://{host}:{req_port}")
 
        self.sockethb = self.context.socket(zmq.REQ)
        self.sockethb.connect(f"tcp://{host}:{req_port}")
 
        print(f"Supervisor connected - ID: {self.id}, Name: {self.name}")
        self.start_zmq_listener()
 
    def set_status(self, status):
        message = {
            "clientId": self.id,
            "name": self.name,
            "supervisorStatus": status
        }
        try:
            with self.req_lock:
                self.socketreq.send_json(message)
                answer = self.socketreq.recv_json()
                print(f"Status changed to {status}:", answer)
                return answer
        except Exception as err:
            print("Error changing status:", err)
            return {"error": str(err)}
 
    def disconnect(self):
        self._running = False
        if self.socketsub:
            self.socketsub.close()
        if self.socketreq:
            self.socketreq.close()
        if self.sockethb:
            self.sockethb.close()
        self.context.term()
 
    def register_as_supervisor(self):
        message = {
            "clientId": self.id,
            "name": self.name,
            "supervisorStatus": "available"
        }
        try:
            with self.req_lock:
                self.socketreq.send_json(message)
                answer = self.socketreq.recv_json()
                print("Registration response:", answer)
                return answer
        except Exception as e:
            print("Error registering:", e)
            return {"error": str(e)}
 
    def send_heartbeats(self):
        consecutive_failures = 0
 
        while self._running:
            try:
                message = {"clientId": self.id}
 
                with self.hb_lock:
                    self.sockethb.send_json(message)
 
                    if self.sockethb.poll(2000, zmq.POLLIN):
                        answer = self.sockethb.recv_json()
                        consecutive_failures = 0
                    else:
                        consecutive_failures += 1
                        print(f"Heartbeat timeout (failures: {consecutive_failures})")
 
                        print("Recreating heartbeat socket...")
                        self.sockethb.close()
                        self.sockethb = self.context.socket(zmq.REQ)
                        self.sockethb.connect("tcp://localhost:5556")
 
            except Exception as e:
                consecutive_failures += 1
                if self._running:
                    print(f"Heartbeat error: {e} (failures: {consecutive_failures})")
 
                    try:
                        self.sockethb.close()
                        self.sockethb = self.context.socket(zmq.REQ)
                        self.sockethb.connect("tcp://localhost:5556")
                        print("Socket recreated after error")
                    except Exception as recreate_error:
                        print(f"Failed to recreate socket: {recreate_error}")
 
            time.sleep(2)
 
    def start_heartbeats(self):
        threadhb = Thread(target=self.send_heartbeats, daemon=True)
        threadhb.start()
 
    def attend_student(self, studentname, body):
        message = {
            "clientId": self.id,
            "name": self.name,
            "message": {"recipient": studentname, "body": body}
        }
        try:
            with self.req_lock:
                self.socketreq.send_json(message)
                answer = self.socketreq.recv_json()
                print("Answer from server:", answer)
                return answer
        except Exception as err:
            print("Error attending student:", err)
            return {"error": str(err)}
 
    def update_status(self, status):
        message = {
            "clientId": self.id,
            "name": self.name,
            "supervisorStatus": status
        }
        try:
            with self.req_lock:
                self.socketreq.send_json(message)
                answer = self.socketreq.recv_json()
                print("Status update response:", answer)
                return answer
        except Exception as err:
            print("Error updating status:", err)
            return {"error": str(err)}
 
    def clear_queue(self):
        message = {
            "clientId": self.id,
            "name": self.name,
            "clearQueue": True
        }
        try:
            with self.req_lock:
                self.socketreq.send_json(message)
                answer = self.socketreq.recv_json()
                print("Clear queue:", answer)
                return answer
        except Exception as err:
            print("Error clearing queue:", err)
            return {"error": str(err)}
 
    def start_zmq_listener(self):
        def listen():
            poller = zmq.Poller()
            poller.register(self.socketsub, zmq.POLLIN)
 
            while self._running:
                socks = dict(poller.poll(200))
                if socks.get(self.socketsub) == zmq.POLLIN:
                    try:
                        parts = self.socketsub.recv_multipart()
                        if len(parts) == 2:
                            topic = parts[0].decode("utf-8")
                            body = parts[1].decode("utf-8")
                        elif len(parts) == 1:
                            topic = "supervisors"
                            body = parts[0].decode("utf-8")
                        else:
                            print(f"Unexpected message format: {len(parts)} parts")
                            continue
 
                        if self.gui_callback is not None:
                            self.gui_callback(topic, body)
                        else:
                            self.handle_broadcast_message(topic, body)
                    except Exception as err:
                        if self._running:
                            print("Listener error:", err)
 
        thread_for_broadcast = threading.Thread(target=listen, daemon=True)
        thread_for_broadcast.start()
 
    def handle_broadcast_message(self, topic, message):
        if topic == "queue":
            print("Queue update:", message)
        elif topic == "supervisors":
            print("Supervisors update:", message)
        elif topic == self.name:
            print(f"Message for {self.name}:", message)
        else:
            print(f"Unknown topic: {topic}")