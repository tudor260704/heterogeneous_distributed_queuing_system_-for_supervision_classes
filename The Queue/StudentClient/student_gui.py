import tkinter as t
import threading
import zmq
from network_client import Network_Client
import json
from tkinter import messagebox
class StudentGUI:
    def __init__(self, root, client):
        self.client=client
        self.root=root
        self.root.title("StudentClient")
        self.root.geometry("1000x700")
        self.heartbeatstart=False
        self.queue_display=None
        self.student_name_textbox=None
        self.pos=None
        self.our_window()

    def on_enter_queue(self):
        if not self.student_name_textbox:
            print("The student name box is still not entered")
            return
        name=self.student_name_textbox.get("1.0","end").strip()
        def worker():
            answer=self.client.enter_queue(name)
            if "ticket" in answer:
                self.client.subscribe_to_personal_messages(name)
                if not self.heartbeatstart:
                    self.client.start_heartbeats()
                    self.heartbeatstart=True
                msg=f"Entered queue: Ticket {answer['ticket']} for {answer.get('name',name)}"
                self.queue_display.insert("end",msg)
            else:
                self.queue_display.insert("end",f"Error (ugh): {answer}")
        threading.Thread(target=worker,daemon=True).start()
    def our_window(self):
        root=self.root
        root.title("Student Window")
        input=t.Frame(root)
        input.pack(pady=10)
        forinput=t.Label(input,text="Enter your name",font=16)
        forinput.grid(row=1,column=0,padx=10,sticky="e")
        self.student_name_textbox=t.Text(input,height=1,width=50)
        self.student_name_textbox.grid(row=1,column=1,padx=10)
        enter_queue_btn=t.Button(root,text="Enter Queue",command=self.on_enter_queue)
        enter_queue_btn.pack(pady=10)
        label_personal=t.Label(root,text="Messages from Supervisor:",font=16)
        label_personal.pack(pady=5)
        self.personal_messages_display=t.Text(root,height=4,width=80)
        self.personal_messages_display.pack(pady=5)
        self.personal_messages_display.config(state="disabled")
        forqueue=t.Label(root,text="Live Queue Messages",font=16)
        forqueue.pack(pady=10)
        frame=t.Frame(root)
        frame.pack(fill="both",expand=True)
        self.queue_display=t.Listbox(frame,height=15,width=50)
        self.client.queue_display=self.queue_display
        self.queue_display.pack(fill="both",expand=True)
        self.pos=t.Label(root,text="Your position is:",font=16)
        self.pos.pack(pady=5)
        forsupervisor=t.Label(root,text="Supervisors who are online right now:",font=16)
        forsupervisor.pack(pady=5)
        self.supervisors_listbox=t.Listbox(root)
        self.supervisors_listbox.pack(fill="both",expand=True)

    def handle_queue_message(self,msg):
        try:
            if self.queue_display is None:
                return
            self.queue_display.delete(0,"end")
            try:
                queue_data=json.loads(msg)
            except Exception as e:
                print("Problems at parsing mesagges:",e)
                self.queue_display.insert("end",f"[server says]: {msg}")
                return
            for idx,item in enumerate(queue_data):
                no=item.get("ticket",idx+1)
                student_name=item.get("name","Unknown")
                line=f"{no}. {student_name}"
                self.queue_display.insert("end",line)
            if self.student_name_textbox:
                typed_name=self.student_name_textbox.get("1.0","end").strip()
                student_pos=None
                for row in queue_data:
                    if row.get("name")==typed_name:
                        student_pos=row.get("ticket")
                        break
                if student_pos is not None:
                    self.pos.config(text=f"Your position right now is: {student_pos}")
                else:
                    self.pos.config(text="You are not in the queue right now sorry.")
        except Exception as err:
            print("something went wrong:",err)
    def handle_supervisor_message(self, msg):
        try:
            if not self.supervisors_listbox:
                return
            
            try:
                supervisors = json.loads(msg)
            except Exception as e2:
                print("couldn t parse the supervisor message",e2)
                return
            
            self.supervisors_listbox.delete(0,"end")
            
            for s in supervisors:
                name = s.get("name","Unknown")
                status = s.get("status","Unknown")
                client_info = s.get("client")
                
                line = f"{name} - {status}"
                if client_info:
                    student_name = client_info.get("name","?")
                    line += f" (helping {student_name})"
                
                self.supervisors_listbox.insert("end", line)
                
        except Exception as err:
            print("Supervisor update failed:", err)
    def handle_personal_message(self, msg):
        try:
            jsondata = json.loads(msg)
            supervisor_name = jsondata.get("supervisor","Unknown supervisor")
            message_body = jsondata.get("message","")
            
            self.personal_messages_display.config(state="normal")
            self.personal_messages_display.insert("end"
            , f"[{supervisor_name}]: {message_body}\n")
            self.personal_messages_display.see("end")
            self.personal_messages_display.config(state="disabled")
            
            
            messagebox.showinfo("Supervisor Alert","Supervisor " 
            + supervisor_name 
            + " is ready.\n\nDetails:\n" + str(message_body))

            
        except Exception as err:
            print("Error handling personal message:", err)