package ds.assignment1;
import org.zeromq.*;
import org.json.*;

import java.io.*;
import java.nio.file.Files;
import java.util.*;
import java.util.concurrent.ConcurrentHashMap;

public class App
{
    private static final int timeBeforeYouDie = 4000;
    private static ZMQ.Socket pubsocket;
    LinkedList<JSONObject> queue = new LinkedList<>();
    Map<String, Student> mapOfStudents = new ConcurrentHashMap<>();
    Map<String, Supervisor> mapOfSupervisors = new ConcurrentHashMap<>();

    public static void main(String[] args)
    {
        new App().start();
    }

    private void saveState()
    {
        try(FileWriter file = new FileWriter("ServerState.json"))
        {
            JSONObject state = new JSONObject();
            JSONArray stud = new JSONArray();
            JSONArray sup = new JSONArray();
            for(Student i: mapOfStudents.values())
            {
                JSONObject aux = new JSONObject();
                aux.put("clientId", i.clientId);
                aux.put("name", i.name);
                aux.put("lastHb", i.lastHb);
                stud.put(aux);
            }

            for (Supervisor i : mapOfSupervisors.values())
            {
                JSONObject aux = new JSONObject();
                aux.put("clientId", i.clientId);
                aux.put("name", i.name);
                aux.put("status", i.status);
                aux.put("lastHb", i.lastHb);
                if (i.client != null)
                    aux.put("client", i.client);
                sup.put(aux);
            }
            JSONArray queueAux = new JSONArray();
            synchronized(queue)
            {
                for(JSONObject entry : queue)
                    queueAux.put(entry);
            }

            state.put("students", stud);
            state.put("supervisors", sup);
            state.put("queue", queueAux);
            file.write(state.toString());
            file.flush();
        } catch (Exception e) {
            e.printStackTrace();
        }
    }

    private void loadState()
    {
        try
        {
            File file = new File("ServerState.json");
            if(!file.exists())
                return;
            String content = new String(Files.readAllBytes(file.toPath()));
            if(content == null)
                return;

            JSONObject state = new JSONObject(content);
            JSONArray students = state.getJSONArray("students");
            for(int i = 0; i < students.length(); i++)
            {
                JSONObject aux = students.getJSONObject(i);
                String clientId = aux.getString("clientId");
                String name = aux.getString("name");
                long lastHb = System.currentTimeMillis();
                Student stud = new Student(clientId, name, lastHb);
                mapOfStudents.put(clientId, stud);
            }
            JSONArray queueAux = state.getJSONArray("queue");
            synchronized(queue)
            {
                for (int i = 0; i < queueAux.length(); i++)
                    queue.add(queueAux.getJSONObject(i));
            }
            if(state.has("supervisors"))
            {
                JSONArray supervisors = state.getJSONArray("supervisors");
                for (int i = 0; i < supervisors.length(); i++)
                {
                    JSONObject aux = supervisors.getJSONObject(i);
                    String clientId = aux.getString("clientId");
                    String name = aux.getString("name");
                    String status = aux.getString("status");
                    long lastHb = System.currentTimeMillis();
                    Supervisor sup = new Supervisor(clientId, name, status, null, lastHb);
                    if (aux.has("client"))
                        sup.client = aux.getJSONObject("client");
                    mapOfSupervisors.put(clientId, sup);
                }
            }
        }
        catch (Exception e) {
            e.printStackTrace();
        }
    }

    public void start()
    {
        try(ZContext context = new ZContext())
        {
            ZMQ.Socket repsocket = context.createSocket(ZMQ.REP);
            repsocket.bind("tcp://localhost:5556");
            pubsocket = context.createSocket(ZMQ.PUB);
            pubsocket.bind("tcp://localhost:5555");

            loadState();
            Thread broadcastThread = new Thread(() -> broadcastlive(pubsocket));
            broadcastThread.start();
            Thread cleanupThread = new Thread(() -> CleanInactive(pubsocket));
            cleanupThread.start();

            while(true)
            {
                String rawRequest = repsocket.recvStr(0);
                System.out.println(rawRequest);
                JSONObject parsed = new JSONObject(rawRequest);
                JSONObject reply = handle(parsed);
                repsocket.send(reply.toString());
            }
        }
    }

    public void broadcastlive(ZMQ.Socket pubsocket)
    {
        while(true)
        {
            broadcastQueue(pubsocket);
            broadcastSupervisors(pubsocket);
            try{
                Thread.sleep(1000);
            } catch (Exception e) {
                break;
            }
        }
    }

    public void broadcastQueue(ZMQ.Socket pubsocket)
    {
        JSONArray query = new JSONArray();
        synchronized(queue)
        {
            for (JSONObject i : queue)
            {
                JSONObject aux = new JSONObject();
                aux.put("name", i.getString("name"));
                aux.put("ticket", i.getInt("ticket"));
                query.put(aux);
            }
        }
        pubsocket.sendMore("queue");
        pubsocket.send(query.toString());
    }

    public void broadcastSupervisors(ZMQ.Socket pubsocket)
    {
        JSONArray query = new JSONArray();
        for(Supervisor i : mapOfSupervisors.values())
        {
            JSONObject aux = new JSONObject();
            aux.put("name", i.name);
            aux.put("status", i.status);
            if (i.client != null)
                aux.put("client", i.client);
            query.put(aux);
        }
        pubsocket.sendMore("supervisors");
        pubsocket.send(query.toString());
    }

    public void CleanInactive(ZMQ.Socket pubsocket)
    {
        while(true)
        {
            long time = System.currentTimeMillis();
            Set<String> removedStudentNames = new HashSet<>();
            Iterator<Map.Entry<String, Student>> it = mapOfStudents.entrySet().iterator();
            while(it.hasNext()) {
                Map.Entry<String, Student> entry = it.next();
                if (time - entry.getValue().lastHb >= timeBeforeYouDie) {
                    String name = entry.getValue().name;
                    removedStudentNames.add(name);
                    it.remove();
                }
            }

            for(String name : removedStudentNames)
            {
                boolean hasOtherClients = false;
                for(Student student : mapOfStudents.values())
                    if(student.name.equals(name))
                    {
                        hasOtherClients = true;
                        break;
                    }
                if(!hasOtherClients)
                {
                    Iterator<JSONObject> it2 = queue.iterator();
                    while(it2.hasNext())
                    {
                        JSONObject entry = it2.next();
                        if(entry.getString("name").equals(name))
                        {
                            it2.remove();
                            for(int i = 0; i < queue.size(); i++)
                                queue.get(i).put("ticket", i + 1);
                            broadcastQueue(pubsocket);
                            saveState();
                            break;
                        }
                    }
                }
            }

            Iterator<Map.Entry<String, Supervisor>> it2 = mapOfSupervisors.entrySet().iterator();
            while(it2.hasNext())
            {
                Map.Entry<String, Supervisor> aux = it2.next();
                if(time - aux.getValue().lastHb >= timeBeforeYouDie)
                {
                    it2.remove();
                    broadcastSupervisors(pubsocket);
                    saveState();
                }
            }

            try
            {
                Thread.sleep(1000);
            }catch(Exception e) {
                break;
            }
        }
    }

    private JSONObject handle(JSONObject req)
    {
        JSONObject rep = new JSONObject();
        if(req.has("clientId"))
        {
            String clientId = req.getString("clientId");
            if(req.has("name"))
            {
                String name = req.getString("name");
                if (req.has("enterQueue"))
                {
                    if (mapOfStudents.containsKey(clientId))
                    {
                        String nameOfClient = mapOfStudents.get(clientId).name;
                        if (!nameOfClient.equals(name))
                        {
                            boolean hasOtherClients = false;
                            for (Student i : mapOfStudents.values())
                                if (i.name.equals(nameOfClient) && !i.clientId.equals(clientId))
                                {
                                    hasOtherClients = true;
                                    break;
                                }
                            if (!hasOtherClients)
                            {
                                synchronized (queue)
                                {
                                    Iterator<JSONObject> it = queue.iterator();
                                    while (it.hasNext())
                                    {
                                        JSONObject aux = it.next();
                                        if (aux.getString("name").equals(nameOfClient))
                                        {
                                            it.remove();
                                            break;
                                        }
                                    }
                                    for (int i = 0; i < queue.size(); i++)
                                        queue.get(i).put("ticket", i + 1);
                                }
                                saveState();
                            }

                            mapOfStudents.get(clientId).name = name;
                            synchronized (queue)
                            {
                                for (JSONObject i : queue)
                                    if (i.getString("name").equals(name))
                                    {
                                        rep.put("name", name);
                                        rep.put("ticket", i.getInt("ticket"));
                                        mapOfStudents.get(clientId).lastHb = System.currentTimeMillis();
                                        broadcastQueue(pubsocket);
                                        return rep;
                                    }
                            }

                            int ticket = queue.size() + 1;
                            JSONObject aux = new JSONObject();
                            aux.put("name", name);
                            aux.put("ticket", ticket);

                            rep.put("name", name);
                            rep.put("ticket", ticket);
                            synchronized (queue) {
                                queue.add(aux);
                            }
                            mapOfStudents.get(clientId).lastHb = System.currentTimeMillis();
                            broadcastQueue(pubsocket);
                            saveState();
                            return rep;
                        }
                        synchronized (queue)
                        {
                            for (JSONObject i : queue)
                                if (i.getString("name").equals(nameOfClient))
                                {
                                    rep.put("name", nameOfClient);
                                    rep.put("ticket", i.getInt("ticket"));
                                    break;
                                }
                        }
                        mapOfStudents.get(clientId).lastHb = System.currentTimeMillis();
                        return rep;
                    }
                    else
                    {
                        synchronized (queue)
                        {
                            for (JSONObject aux : queue)
                                if (aux.getString("name").equals(name))
                                {
                                    Student aux2 = new Student(clientId, name, System.currentTimeMillis());
                                    mapOfStudents.put(clientId, aux2);
                                    rep.put("name", name);
                                    int ticket = aux.getInt("ticket");
                                    rep.put("ticket", ticket);
                                    System.out.println("Client " + clientId + " connected to a existing studentClient that is actually in the queue: " + name);
                                    return rep;
                                }
                        }
                        int ticket = queue.size() + 1;
                        JSONObject aux = new JSONObject();
                        aux.put("name", name);
                        aux.put("ticket", ticket);

                        rep.put("name", name);
                        rep.put("ticket", ticket);
                        synchronized (queue) {
                            queue.add(aux);
                        }
                        broadcastQueue(pubsocket);
                        Student aux2 = new Student(clientId, name, System.currentTimeMillis());
                        mapOfStudents.put(clientId, aux2);
                        saveState();
                        return rep;
                    }
                } else
                if (req.has("message"))
                {
                    JSONObject msg = req.getJSONObject("message");
                    String recipient = msg.getString("recipient");
                    String body = msg.getString("body");
                    boolean studentFound = false;
                    synchronized (queue)
                    {
                        Iterator<JSONObject> it = queue.iterator();
                        while (it.hasNext())
                        {
                            JSONObject aux = it.next();
                            if (aux.getString("name").equals(recipient))
                            {
                                JSONObject aux2= new JSONObject();
                                aux2.put("supervisor", name);
                                aux2.put("message", body);
                                pubsocket.sendMore(recipient);
                                pubsocket.send(aux2.toString());
                                Supervisor sup = mapOfSupervisors.get(clientId);
                                if (sup != null) {
                                    sup.status = "occupied";
                                    sup.client = new JSONObject();
                                    int ticket = aux.getInt("ticket");
                                    sup.client.put("ticket", ticket);
                                    sup.client.put("name", recipient);
                                }
                                it.remove();
                                for (int i = 0; i < queue.size(); i++)
                                    queue.get(i).put("ticket", i + 1);
                                studentFound = true;
                                break;
                            }
                        }
                    }
                    if (studentFound)
                    {
                        broadcastQueue(pubsocket);
                        broadcastSupervisors(pubsocket);
                        saveState();
                    }
                    else
                    {
                        rep.put("error", "student_not_found404");
                        rep.put("msg", "Student not in queue");
                    }
                    if (mapOfSupervisors.containsKey(clientId))
                        mapOfSupervisors.get(clientId).lastHb = System.currentTimeMillis();
                    return rep;
                }
                else
                    if (req.has("supervisorStatus"))
                    {
                        String statusOfSupervisor = req.getString("supervisorStatus");
                        Supervisor existingSup = mapOfSupervisors.get(clientId);
                        if (existingSup != null && !existingSup.name.equals(name))
                            mapOfSupervisors.remove(clientId);
                        Supervisor sup = mapOfSupervisors.get(clientId);
                        if (sup == null)
                        {
                            sup = new Supervisor(clientId, name, statusOfSupervisor, null, System.currentTimeMillis());
                            mapOfSupervisors.put(clientId, sup);
                        }
                        else
                        {
                            sup.name = name;
                            sup.status = statusOfSupervisor;
                            sup.lastHb = System.currentTimeMillis();
                            if (statusOfSupervisor.equals("available"))
                                sup.client = null;
                        }
                        broadcastSupervisors(pubsocket);
                        saveState();
                        return rep;
                    }
                    else
                        if (req.has("clearQueue"))
                        {
                            if (!mapOfSupervisors.containsKey(clientId))
                            {
                                rep.put("error", "not_a_supervisor_400");
                                rep.put("msg", "only supervisors can clear the queue okay?");
                                return rep;
                            }
                            int howManyRemovedStudents;
                            synchronized (queue)
                            {
                                howManyRemovedStudents = queue.size();
                                queue.clear();
                            }
                            System.out.println("Bye Bye "+howManyRemovedStudents+" students, take care!");
                            mapOfSupervisors.get(clientId).lastHb = System.currentTimeMillis();
                            broadcastQueue(pubsocket);
                            saveState();
                            return rep;
                        }
            }
            else
            {
                if(mapOfStudents.containsKey(clientId))
                    mapOfStudents.get(clientId).lastHb = System.currentTimeMillis();
                else if(mapOfSupervisors.containsKey(clientId))
                    mapOfSupervisors.get(clientId).lastHb = System.currentTimeMillis();
                return rep;
            }
        }
        else
        {
            rep.put("error", "missing_clientId_400");
            rep.put("msg", "clientId is required so put it in please!");
        }
        return rep;
    }

    private static class Student {
        String clientId;
        String name;
        long lastHb;
        Student(String clientId, String name, long lastHb)
        {
            this.clientId = clientId;
            this.name = name;
            this.lastHb = lastHb;
        }
    }

    private static class Supervisor
    {
        String clientId;
        String name;
        String status;
        JSONObject client;
        long lastHb;
        Supervisor(String clientId, String name, String status, JSONObject client, long lastHb)
        {
            this.clientId = clientId;
            this.name = name;
            this.status = status;
            this.client = client;
            this.lastHb = lastHb;
        }
    }
}