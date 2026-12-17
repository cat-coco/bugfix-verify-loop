import com.sun.net.httpserver.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.io.*;

// Synthetic local HTTP adapter. It never reads the knowledge model or test expectations.
public class Serve {
    public static void main(String[] args) throws Exception {
        var server=HttpServer.create(new InetSocketAddress("127.0.0.1",Integer.parseInt(args[0])),0);
        server.createContext("/",x->{
            try(x) {
                try {
                    var q=new HashMap<String,String>();
                    for(String kv:x.getRequestURI().getQuery().split("&")){
                        String[] p=kv.split("=");
                        q.put(p[0],p[1]);
                    }
                    int amount=Integer.parseInt(q.get("cents"));
                    boolean company=Boolean.parseBoolean(q.get("corporate"));
                    boolean express=Boolean.parseBoolean(q.get("express"));
                    int fee=switch (x.getRequestURI().getPath()) {
                        case "/preview" -> Fees.preview(amount,company,express);
                        case "/settle" -> Fees.settle(amount,company,express);
                        default -> throw new IllegalArgumentException();
                    };
                    byte[] bytes=("{\"code\":0,\"data\":{\"fee\":"+fee+",\"net\":"+(amount-fee)+"}}")
                        .getBytes(StandardCharsets.UTF_8);
                    x.getResponseHeaders().set("Content-Type","application/json");
                    x.sendResponseHeaders(200,bytes.length);
                    x.getResponseBody().write(bytes);
                } catch(IllegalArgumentException e) { x.sendResponseHeaders(400,-1); }
            }
        });
        server.start();
        System.out.println(server.getAddress().getPort());
        System.out.flush();
        System.in.read();
        server.stop(0);
    }
}
