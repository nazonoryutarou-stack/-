package jp.chollima.npu;

import android.app.*;
import android.content.*;
import android.content.res.AssetManager;
import android.os.*;
import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.lang.reflect.*;
import java.util.Arrays;

public class NpuService extends Service {
    static volatile String status="停止中";
    static final int PORT=18766;
    static final String MODEL="sherpa-onnx-qnn-5-seconds-sense-voice-zh-en-ja-ko-yue-2024-07-17-int8-android-aarch64";
    static final String BASE="com.k2fsa.sherpa.onnx.";
    static final String[] LANG={"auto","ko","ja","en","zh","yue"};
    private volatile boolean active;
    private volatile ServerSocket server;
    private volatile Socket client;
    private Thread worker;
    private Object recognizer;
    private String loadedLang;
    @Override public IBinder onBind(Intent i){return null;}
    @Override public int onStartCommand(Intent i,int flags,int id){
        if(worker!=null&&worker.isAlive())return START_NOT_STICKY;
        NotificationManager nm=getSystemService(NotificationManager.class);
        nm.createNotificationChannel(new NotificationChannel("npu","千里馬 NPU",NotificationManager.IMPORTANCE_LOW));
        PendingIntent pi=PendingIntent.getActivity(this,0,new Intent(this,MainActivity.class),PendingIntent.FLAG_IMMUTABLE);
        startForeground(1,new Notification.Builder(this,"npu").setSmallIcon(android.R.drawable.ic_btn_speak_now)
            .setContentTitle("千里馬 NPU").setContentText("端末内の音声認識を受け付けています").setContentIntent(pi).setOngoing(true).build());
        active=true;worker=new Thread(this::serve,"chollima-npu");worker.start();return START_NOT_STICKY;
    }
    private static Object get(Object o,String name)throws Exception{return o.getClass().getMethod("get"+name).invoke(o);}
    private static void set(Object o,String name,Class<?> type,Object val)throws Exception{o.getClass().getMethod("set"+name,type).invoke(o,val);}
    private File asset(String name)throws IOException{
        File dir=new File(getFilesDir(),"qnn");if(!dir.exists()&&!dir.mkdirs())throw new IOException("model directory");
        File f=new File(dir,name);if(f.isFile()&&f.length()>0)return f;
        File temp=new File(dir,name+".tmp");
        try(InputStream in=getAssets().open(MODEL+"/"+name);OutputStream out=new FileOutputStream(temp)){
            byte[] b=new byte[65536];int n;while((n=in.read(b))!=-1)out.write(b,0,n);
        }
        if(!temp.renameTo(f))throw new IOException("model rename");return f;
    }
    private void init(String lang)throws Exception{
        if(recognizer!=null&&lang.equals(loadedLang))return;
        release();status="QNNモデル初期化中: "+lang;
        Class<?> rc=Class.forName(BASE+"OfflineRecognizer");
        String lib=getApplicationInfo().nativeLibraryDir;
        rc.getMethod("prependAdspLibraryPath",String.class).invoke(null,lib);
        Class<?> configClass=Class.forName(BASE+"OfflineRecognizerConfig");
        Object config=configClass.getConstructor().newInstance();
        Object model=get(config,"ModelConfig"),sense=get(model,"SenseVoice"),qnn=get(sense,"QnnConfig");
        set(model,"Provider",String.class,"qnn");
        set(model,"Tokens",String.class,asset("tokens.txt").getAbsolutePath());
        set(model,"NumThreads",int.class,2);
        set(sense,"Model",String.class,asset("libmodel.so").getAbsolutePath());
        set(sense,"Language",String.class,lang);
        set(qnn,"BackendLib",String.class,new File(lib,"libQnnHtp.so").getAbsolutePath());
        set(qnn,"SystemLib",String.class,new File(lib,"libQnnSystem.so").getAbsolutePath());
        set(qnn,"ContextBinary",String.class,new File(getFilesDir(),"qnn/model.bin").getAbsolutePath());
        recognizer=rc.getConstructor(AssetManager.class,configClass).newInstance(null,config);
        loadedLang=lang;status="QNN準備完了: "+lang;
    }
    private void release(){
        if(recognizer!=null){try{recognizer.getClass().getMethod("release").invoke(recognizer);}catch(Exception ignored){}recognizer=null;}
        loadedLang=null;
    }
    private String decode(byte[] pcm)throws Exception{
        float[] samples=new float[pcm.length/2];
        for(int i=0;i<samples.length;i++)samples[i]=(short)((pcm[2*i]&255)|(pcm[2*i+1]<<8))/32768f;
        Object stream=recognizer.getClass().getMethod("createStream").invoke(recognizer);
        try{
            Class<?> cls=stream.getClass();
            cls.getMethod("acceptWaveform",float[].class,int.class).invoke(stream,samples,16000);
            recognizer.getClass().getMethod("decode",cls).invoke(recognizer,stream);
            Object result=recognizer.getClass().getMethod("getResult",cls).invoke(recognizer,stream);
            return (String)get(result,"Text");
        }finally{stream.getClass().getMethod("release").invoke(stream);}
    }
    private static void reply(DataOutputStream out,String text)throws IOException{
        byte[] b=text.getBytes(StandardCharsets.UTF_8);out.writeInt(b.length);out.write(b);out.flush();
    }
    private void serve(){
        try{
            byte[] token=new byte[32];try(DataInputStream in=new DataInputStream(getAssets().open("bridge.key"))){in.readFully(token);}
            try(ServerSocket ss=new ServerSocket()){
                server=ss;ss.setReuseAddress(true);ss.bind(new InetSocketAddress("127.0.0.1",PORT));
                status="接続待機中 / 127.0.0.1:"+PORT;
                while(active){
                    try(Socket s=ss.accept()){
                        client=s;s.setSoTimeout(10000);
                        DataInputStream in=new DataInputStream(new BufferedInputStream(s.getInputStream()));
                        DataOutputStream out=new DataOutputStream(s.getOutputStream());
                        byte[] header=new byte[4],key=new byte[32];in.readFully(header);in.readFully(key);
                        if(!Arrays.equals(header,new byte[]{67,72,65,49})||!MessageDigest.isEqual(key,token))continue;
                        int language=in.readUnsignedByte();if(language>=LANG.length)continue;
                        init(LANG[language]);reply(out,"READY");s.setSoTimeout(60000);
                        while(active){
                            int len=in.readInt();if(len==0)break;
                            if(len<0||len>160000||len%2!=0)throw new IOException("Invalid PCM size");
                            byte[] pcm=new byte[len];in.readFully(pcm);long t=SystemClock.elapsedRealtime();
                            String result=decode(pcm);reply(out,result);
                            status="QNN認識中 / "+(SystemClock.elapsedRealtime()-t)+" ms";
                        }
                    }catch(EOFException ignored){}catch(Exception e){status="接続エラー: "+e;android.util.Log.e("ChollimaNpu","request",e);}
                    finally{client=null;}
                }
            }
        }catch(Exception e){status="起動エラー: "+e;android.util.Log.e("ChollimaNpu","server",e);}
        finally{release();server=null;active=false;stopSelf();}
    }
    @Override public void onDestroy(){
        active=false;try{if(client!=null)client.close();}catch(IOException ignored){}
        try{if(server!=null)server.close();}catch(IOException ignored){}
        status="停止中";super.onDestroy();
    }
    @Override public void onTimeout(int startId,int fgsType){stopSelf();}
}