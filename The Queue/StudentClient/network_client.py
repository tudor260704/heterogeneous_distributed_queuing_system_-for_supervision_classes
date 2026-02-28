import zmq
from threading import Thread
import time
import uuid
import threading
import json

class Network_Client:
    def __init__(self):
        self.context=zmq.Context()
        self.socketsub=None 
        self.socketreq=None 
        self.sockethb=None
        self.gui_callback=None
        self.ID=str(uuid.uuid4())
        self._running=True
        self.supervisor_callback=None
        self.personal_message_callback=None
        self.current_student_name=None
        self.req_lock=threading.Lock()
        self.hb_lock=threading.Lock()
    
    def connect(self,host,sub_port,req_port):
        self.socketsub=self.context.socket(zmq.SUB)
        self.socketsub.connect(f"tcp://{host}:{sub_port}")
        self.socketsub.setsockopt_string(zmq.SUBSCRIBE,"queue")
        self.socketsub.setsockopt_string(zmq.SUBSCRIBE,"supervisors")
        
        self.socketreq=self.context.socket(zmq.REQ)
        self.socketreq.connect(f"tcp://{host}:{req_port}")
        
        self.sockethb=self.context.socket(zmq.REQ)
        self.sockethb.connect(f"tcp://{host}:{req_port}") 
        
        self.startzmqlistener()
    
    def enter_queue(self,name):
        self.current_student_name=name
        message={
            "clientId": self.ID,
            "name": name,
            "enterQueue": True
        }
        try:
            with self.req_lock:
                self.socketreq.send_json(message)
                response=self.socketreq.recv_json()
                
                if "error" in response:
                    print(f"Error after trying entering queue:{response.get('error')}")
                else:
                    print(f"Entered queue with success:{name} (ticket #{response.get('ticket')})")
                return response
        except Exception as e:
            print(f"Error sending queue request: {e}")
            return {"error":str(e)}
    
    def send_heartbeats(self):
        consecutive_failures=0
        
        while self._running:
            try:
                message={"clientId": self.ID}
                with self.hb_lock:
                    self.sockethb.send_json(message)
                    if self.sockethb.poll(2000,zmq.POLLIN): 
                        answer=self.sockethb.recv_json()
                        consecutive_failures=0
                    else:
                        consecutive_failures+=1
                        print(f"Timeout in heartbeat (failures: {consecutive_failures})")
                        self.sockethb.close()
                        self.sockethb=self.context.socket(zmq.REQ)
                        self.sockethb.connect("tcp://localhost:5556")
                                
            except Exception as e:
                consecutive_failures+=1
                if self._running:
                    print(f"failures: consecutive_failures, heartbeat error:{e}")
                    try:
                        self.sockethb.close()
                        self.sockethb=self.context.socket(zmq.REQ)
                        self.sockethb.connect("tcp://localhost:5556")
                    except Exception as e2:
                        print(f"Failed to recreate socket: {e2}")                         
            time.sleep(2) 
    
    def start_heartbeats(self):
        thread_hb=Thread(target=self.send_heartbeats, daemon=True)
        thread_hb.start()
    
    def startzmqlistener(self):
        def workToDo():
            while self._running:
                try:
                    parts=self.socketsub.recv_multipart()
                    if len(parts)==2:
                        topic=parts[0].decode("utf-8")
                        body=parts[1].decode("utf-8")
                    elif len(parts)==1:
                        topic="supervisors"
                        body=parts[0].decode("utf-8")
                    else:
                        continue
                    if topic=="queue":
                        if self.gui_callback:
                            self.gui_callback(body)
                    elif topic=="supervisors":
                        if self.supervisor_callback:
                            self.supervisor_callback(body)
                    else:
                        if self.personal_message_callback:
                            self.personal_message_callback(body)
                            
                except Exception as e:
                    if self._running:
                        print(f"Error of zmq listener: {e}")
                    break
                    
        work=threading.Thread(target=workToDo,daemon=True)
        work.start()

    def set_personal_message_callback(self,callback_function):
        """Set callback for personal messages from supervisor"""
        self.personal_message_callback=callback_function
    
    def set_gui_callback(self,callback_function):
        self.gui_callback=callback_function
        
    def set_supervisor_callback(self,callback_function): 
        self.supervisor_callback=callback_function
    
    def subscribe_to_personal_messages(self,student_name):
        if self.socketsub and student_name:
            self.socketsub.setsockopt_string(zmq.SUBSCRIBE,student_name)
            print(f"Subscribed to personal messages for:{student_name}")