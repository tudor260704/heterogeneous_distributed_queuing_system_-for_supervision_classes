from network_client import Network_Client
from student_gui import StudentGUI
import tkinter as tk
import sys
if __name__=="__main__":
    host="localhost"
    sub_port="5555"
    req_port="5556"
    if len(sys.argv)>=2:
        host=sys.argv[1]
    if len(sys.argv)>=3:
        sub_port=sys.argv[2]
    if len(sys.argv)>=4:
        req_port=sys.argv[3]
    root=tk.Tk()
    studentclient=Network_Client()
    gui=StudentGUI(root,studentclient)
    studentclient.set_gui_callback(gui.handle_queue_message)
    studentclient.set_supervisor_callback(gui.handle_supervisor_message)
    studentclient.set_personal_message_callback(gui.handle_personal_message)
    studentclient.connect(host,sub_port,req_port)
    root.mainloop()
    studentclient.context.destroy()