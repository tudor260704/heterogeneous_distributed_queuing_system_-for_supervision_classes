import tkinter as t
import threading
import zmq
from supervisor_network import Supervisor_Network
import json
 
class Supervisor_GUI:
    def __init__(self, root, supervisor):
        self.sup = supervisor
        self.root = root
        self.root.title("SupervisorClient")
        self.root.geometry("1000x700")
        self.heartbeatstart = False
        self._connect = False
        self.queue_data = []
        self.supervisor_list = []
        self.q = None
        self.n_txt = None
        self.msg_box = None
        self.status = None
        self.slistbox = None
        self.paused = False
        self.attent = None
        self.brk_btn = None
        self.our_window()
 
    def our_window(self):
        win = self.root
        win.title("Supervisor Window")
        name = t.Frame(win)
        name.pack(pady=10)
        labeln = t.Label(name, text="Enter supervisor name:", font=16)
        labeln.grid(row=1, column=0, padx=10, sticky="e")    
        self.n_txt = t.Text(name, height=1, width=30)
        self.n_txt.grid(row=1, column=1, padx=10)
        self.n_txt.insert("1.0", self.sup.name)
 
        cn_btn = t.Button(win, text="connect", command=self.on_connect_supervisor)
        cn_btn.pack(pady=10)
 
        self.status = t.Label(win, text="Not Connected", font=10)
        self.status.pack(pady=5)

        self.brk_btn = t.Button(win, text="be occupied", command=self.toggle_break, state="disabled")
        self.brk_btn.pack(pady=5)
 
        mesaage = t.Frame(win)
        mesaage.pack(pady=10)
        msg = t.Label(mesaage, text="Message for student:", font=12)
        msg.pack()
        self.msg_box = t.Text(mesaage, height=5, width=50)
        self.msg_box.pack()
        self.msg_box.insert("1.0", "You can now receive supervision")
 
        btn_frame = t.Frame(win)
        btn_frame.pack(pady=10)
        self.attent = t.Button(btn_frame, text="attend the first student", command=self.on_attend_student)
        self.attent.pack(side="left", padx=10)
        clr_btn = t.Button(btn_frame, text="clear the queue", command=self.clear_queue)
        clr_btn.pack(side="left", padx=10)
 
        t.Label(win, text="Live Queue", font=16).pack(pady=10)
        qframe = t.Frame(win)
        qframe.pack(fill="both", expand=True)
        self.q = t.Listbox(qframe, height=15, width=50)
        self.q.pack(fill="both", expand=True)
 
        t.Label(win, text="Supervisors who are online right now:", font=10).pack(pady=5)
        self.slistbox = t.Listbox(win)
        self.slistbox.pack(fill="both", expand=True)
 
    def on_connect_supervisor(self): 
        if not self.n_txt:
            self.q.insert("end", "error name textbox not initialized")
            return
 
        name = self.n_txt.get("1.0", "end").strip()
        if not name:
            self.q.insert("end", "error please enter a supervisor name")
            return
 
        self.sup.name = name
 
        def worker():
            try:
                answer = self.sup.register_as_supervisor()
                if "error" not in answer:
                    self._connect = True
                    self.status.config(text=f"Connected as {name} - available")
                    self.brk_btn.config(state="normal")
 
                    if not self.heartbeatstart:
                        self.sup.start_heartbeats()
                        self.heartbeatstart = True
                    self.q.insert("end", f"Supervisor {name} connected successfully")
                else:
                    self.status.config(text="Connection failed")
                    self.q.insert("end", f"Error: {answer.get('error', 'Unknown error')}")
            except Exception as excep:
                self.status.config(text="Connection failed")
                self.q.insert("end", f"Connection error: {excep}")
 
        threading.Thread(target=worker, daemon=True).start()
 
    def on_attend_student(self):
        if not self._connect:
            self.q.insert("end", "error not connected yet")
            return
        if not self.queue_data:
            self.q.insert("end", "error There are no students in the queue")
            return
        if self.paused:
            self.q.insert("end", "error You are occupied, resume work first")
            return

        first_student = self.queue_data[0]
        name = first_student.get("name")
        body = self.msg_box.get("1.0", "end").strip()

        def worker():
            try:
                self.sup.set_status("pending")
                self.sup.attend_student(name, body)
                msg = f"Attending student: {name}"
                self.q.insert("end", msg)
                self.status.config(text=f"Connected as {self.sup.name} - Pending")
            except Exception as excep:
                self.q.insert("end", f"Failed to attend student: {excep}")
        threading.Thread(target=worker, daemon=True).start()

    def handle_queue_message(self, msg):
        try:
            if not self.q:
                return
            try:
                queue = json.loads(msg)
            except Exception as err:
                print("error parsing queue:",err)
                self.q.insert("end", f"[server]: {msg}")
                return
 
            self.queue_data = queue
            self.q.delete(0, "end")
            for idx, item in enumerate(queue):
                ticket = item.get("ticket", idx + 1)
                studentname = item.get("name", "Unknown")
                line = f"{ticket}. {studentname}"
                self.q.insert("end", line)
        except Exception as err:
            print("queue handling failed:", err)
 
    def handle_supervisor_msg(self, msg):
        try:
            if not self.slistbox:
                return
            try:
                sup = json.loads(msg)
            except Exception as err:
                print("error parsing the supervisor:",err)
                return
 
            self.supervisor_list = sup
            self.slistbox.delete(0, "end")
 
            for supervisor in sup:
                name = supervisor.get("name", "Unknown")
                status = supervisor.get("status", "Unknown")
                client = supervisor.get("client")
                line = f"{name} ------- {status}"
                if client:
                    line += f" with {client.get('name', '?')}"
                self.slistbox.insert("end", line)
        except Exception as err:
            print("supervisors's update failed:", err)
 
    def handle_broadcast_message(self, topic, body):
        if topic == "queue":
            self.handle_queue_message(body)
        elif topic == "supervisors":
            self.handle_supervisor_msg(body)
        elif topic == self.sup.name:
            self.q.insert("end", f"[Personal]: {body}")
 
    def clear_queue(self):
        if not self._connect:
            self.q.insert("end", "error not connected yet")
            return
 
        try:
            result = self.sup.clear_queue()
            if "error" not in result:
                self.queue_data = []
                self.q.delete(0, "end")
                self.q.insert("end", "queue cleared successfully")
            else:
                self.q.insert("end", f"error clearing queue: {result.get('error', 'Unknown error')}")
        except Exception as excep:
            self.q.insert("end", f"failed to clear queue: {excep}")
 
    def toggle_break(self):
        if not self._connect:
            self.q.insert("end", "error not connected yet")
            return
        self.paused = not self.paused

        if self.paused:
            new_status = "occupied" 
            button_text = "Available"
            statustxt = "Occupied"
            self.attent.config(state="disabled") 
        else:
            new_status = "available"  
            button_text = "Occupied"
            statustxt = "Available"
            self.attent.config(state="normal") 

        def worker():
            try:
                result = self.sup.set_status(new_status)
                if "error" not in result:

                    if new_status == "available":
                        sup = self.sup
                          
                    self.status.config(text=f"Connected as {self.sup.name} - {statustxt}")
                    self.brk_btn.config(text=button_text)
                    self.q.insert("end", f"Status changed to {statustxt}")
                else:
                    self.paused = not self.paused
                    attend_state = "normal" if not self.paused else "disabled"
                    self.attent.config(state=attend_state)
                    self.q.insert("end", f"error changing status {result.get('error', 'Unknown error')}")
            except Exception as excep:
                self.paused = not self.paused
                attend_state = "normal" if not self.paused else "disabled"
                self.attent.config(state=attend_state)
                self.q.insert("end", f"Failed to change status: {excep}")

        threading.Thread(target=worker, daemon=True).start()