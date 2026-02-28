from supervisor_network import Supervisor_Network
from supervisor_gui import Supervisor_GUI  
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
    supervisor=Supervisor_Network("")
    gui=Supervisor_GUI(root,supervisor)
    supervisor.gui_callback=gui.handle_broadcast_message
    supervisor.connect(host,sub_port,req_port)
    root.mainloop()
    supervisor.disconnect()