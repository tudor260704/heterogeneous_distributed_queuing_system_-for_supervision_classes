Name:
    Oltean Tudor
For the StudentClient and for the SupervisorClient I have used: 
    Python - version 3.13.7 using Visual Studio Code - version 1.104.2 
    Pyzmq - version: 27.1.0
For the Server I have used:
    Java - temurin-21.0.8 using InteliJ IDEA - version 2025.2.2(Ultimate Edition)
    Jeromq - version : 0.6.0

# How does it run?

## Client side

Inside the client's main.py program I can change to which host I want to connect: ds.iit.his.se or localhost.  
Once the user has decided to which host he wants to connect, I can run the main program and he will find himself to a client page, where he can introduce what name he wants. After that, he will place himself into the queue. If he chose the localhost, I need to first open up the server connection and then the user can place himself into the queue. As long as the client doesn't disconnect for more than 4 seconds, he will retain his position in the queue. All clients that have the same name, will have the same ticket.  

The user will always know multiple information at all times: The position that he will be placed into the queue, all the supervisors that are online and the other clients that are in the queue and their positions as well.  
The client can be "attended" by a available supervisor. If he is, he will recieve a custom message that the supervisor wrote to him and after he has been attended, he will be kicked out of the queue, and the queue will move up.  
In case of an error, the user will be informed via the gui. In case of a server crash and restart, the clients should retain their positions before the crash.

## Server side

The server is the heart of the project.   
In terms of localhost, he is comunicating with all students and all supervisors. He accepts new students entering the queue (following a standard FIFO pattern), removes students that are inactive for more than 4 seconds and publishes any changes to all connected clients.   
He is also responsible for memorizing in a JSON File on which positions in the queue are all the students, so in case of a crash, he can restart and allow all the students and supervisors to re-stablish their place in the queue.

## Supervisor side

The role of the Supervisor is one to "attend" to students.

Once the program of the supervisor is running, the user can enter a name and connect in the "supervisors that are online" area, becoming "available" for the students. After that, he can choose to either help a student, thus becoming "pending with student X", after he hits the "Attend First Student" button or he can become "occupied" and do nothing after he presses the "Set Occupied" button. He can become "available" with a push of a button called "Connect".  

The supervisor can also write custom messages to the person that he is attending, and after that, he will remove the first person that is in the queue and the queue will move up, respecting the FIFO pattern of the queue, and the supervisor will be "available" again.   
If in case of a server crash and restart, the supervisor will be in his state as if nothing had happend.

## ZMQ and how it is installed
For my project, I have used two versions of *Zmq*.  
For the python part of the project, I have used *Pyzmq* and *Tkinter* for the GUI. I have installed *Pyzmq* using the command *"pip install pyzmq"*, using the lastest version of pip(25.2, python 3.13). I have installed *Tkinter* using the command *pip install tkinter*. 

For the server part of my project, I have used maven dependencies. In my pom.xml, I have used two dependencies. First one is the *Jeromq*, *version 0.6.0*, and the second one is *json* dependency, *version 20250517*


# API project

Our application has a ZeroMQ (ZMQ) interface allowing client applications to join the queue and follow any events. All communication between clients and servers take the form of JSON objects.
Client and server communicates through two ZMQ patterns, a publisher/subscriber pattern where the server broadcasts updates to all clients, and a request/reply pattern where clients can send requests and get individual responses from the server. The two patterns use different network ports and as such both server and client maintain two sockets for communication, one for each communication pattern. 

# Broadcast messages

Broadcast messages are published by server to all subscribed clients using the ZMQ pub/sub pattern.

## Queue status

Sent to all clients in response to new subscribers or changes in the queue, for example new clients entering the queue or students receiving supervision. The queue status is an ordered array of Queue tickets, where the first element represent the first student in the queue.
### Sent by: *server* Topic: *queue*

```
[ 
    {"ticket": <index>, "name": "<name>"}, ... 
]
```

## Supervisor status

Sent to all clients in response to new subscribers or changes in the list of supervisors, for example new supervisors connecting or when the status of a supervisor changes.

### Sent by: *server* Topic: *supervisors*

```
[ 
    {"name": <name>, "status": "pending"|"available" "occupied", "client": undefined|{"ticket":<index>, "name":"<name>"}}, ... 
]
```

## User messages
The server will also publish messages directly to individual users (students). These messages are received by all clients representing that user. These messages may for example indicate that it's the user's turn to receive supervision.

### Sent by: *server* Topic: *name of user*

```
{
    "supervisor":"<name of supervisor>",
    "message":"<message from supervisor>"
}
```

# Request/reply messages

Requests are sent by clients with individual responses from the server.
Each request must specify a clientId. The clientId is a universally unique identifier (UUID) chosen by each client. Requests may also comprise a name. The name may be shared between several clients and identifies the queuing user. Two or more clients connected with the same name represent the same user, and thus holds a single shared place in the queue.

## Enter queue

Indicates that a user with specified name want to enter the queue.
A single user may connect through several clients. If another client with the same name is already connected, both clients hold the same place in the queue. 
### Sent by: *client*. Expected response from server: *Queue ticket*.

```
{
    "clientId": "<unique id string>",
    "name": "<name>",
    "enterQueue": true
}
```

## Queue ticket

Indicates that the client with specified name and ticket has entered the queue. Sent by: *server*.
```
{
    "name": "<name>",
    "ticket": <index>
}
```

## Message request

The server accepts message requests from supervisor clients. A message request results in a User message being sent to listening clients. For test purposes, student clients can send messages to themselves, simulating the presence of a supervisor. Sent by: *client*.

```
{
    "clientId": "<unique id string>",
    "name": "<name>",
    "message": {"recipient": "<name>", "body": "<message content>"}
}
```

## Heartbeat

All clients are expected to send a regular messages (heartbeats) to indicate that they want to maintain their plaice in the queue. Clients with a heartbeat interval larger than 4 seconds will be considered inactive, and will be removed from queue. Sent by: client. Expected response from server: *{}*.

```
{
    "clientId": "<unique id string>"
}
```

## Error message

Sent in response to any client message that does not follow the specified API. The server may also use this message type to indicate other types of errors, for example invalid name strings. Sent by: *server*.
```
{
    "error": "<error type>",
    "msg": "<error description>"
}
```

## Clearing queue

This is the custom part of the API. The clearing queue mechanisim is there in case a supervisor wants to remove every student from the queue.
The server will count how many students were in the queue and will print out a message of how students it removed.  
Example of message: "Bye bye X students" 
### Sent by: *server* Topic: *supervisors*

```
{
    "clientId": self.id,
    "name": self.name,
    "clearQueue": True
}
```

## Supervisor status part II

I have expanded a bit the Supervisor status, so now, he has implemented the three status. Firstly, he has to connect to the server. Once he is connected, he can be in "available", "pending" or "occupied". When he is available, he can help the first student out. After he presses the "Attend the first student button", he becomes "occupied". After a while, if the supervisor decides to take a break, he can hit a button and becomes "pending". He cannot help other students in this point and he has to come back online, to help other students.