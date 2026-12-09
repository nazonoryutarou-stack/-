package local.chollima.gravity;
import android.app.*;
import android.content.*;
import android.content.pm.ServiceInfo;
import android.media.*;
import android.media.projection.*;
import android.os.*;
import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;

public class CaptureService extends Service {
    volatile boolean running;
    volatile AudioRecord record;
    volatile Socket socket;
    MediaProjection projection;
    Thread thread;
    final Handler main=new Handler(Looper.getMainLooper());
    @Override public IBinder onBind(Intent i){return null;}
    @Override public int onStartCommand(Intent i,int flags,int id){
        if(i==null){stopSelf();return START_NOT_STICKY;}
        if("stop".equals(i.getAction())){stopSelf();return START_NOT_STICKY;}
        if(running)return START_NOT_STICKY;
        boolean mic=i.getBooleanExtra("mic",false);
        NotificationManager nm=getSystemService(NotificationManager.class);
        nm.createNotificationChannel(new NotificationChannel("capture","音声入力",NotificationManager.IMPORTANCE_LOW));
        PendingIntent stop=PendingIntent.getService(this,1,new Intent(this,CaptureService.class).setAction("stop"),PendingIntent.FLAG_IMMUTABLE);
        Notification n=new Notification.Builder(this,"capture").setSmallIcon(android.R.drawable.ic_btn_speak_now)
            .setContentTitle("千里馬 音声入力中").setContentText(mic?"マイク":"指定アプリの内部音声")
            .setOngoing(true).addAction(new Notification.Action.Builder(null,"停止",stop).build()).build();
        startForeground(1,n,mic?ServiceInfo.FOREGROUND_SERVICE_TYPE_MICROPHONE:ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PROJECTION);
        try {
            AudioFormat format=new AudioFormat.Builder().setEncoding(AudioFormat.ENCODING_PCM_16BIT)
                .setSampleRate(16000).setChannelMask(AudioFormat.CHANNEL_IN_MONO).build();
            AudioRecord.Builder builder=new AudioRecord.Builder().setAudioFormat(format)
                .setBufferSizeInBytes(Math.max(6400,AudioRecord.getMinBufferSize(16000,AudioFormat.CHANNEL_IN_MONO,AudioFormat.ENCODING_PCM_16BIT)*2));
            if(mic)builder.setAudioSource(MediaRecorder.AudioSource.VOICE_RECOGNITION);
            else{
                Intent data=i.getParcelableExtra("projection");
                projection=getSystemService(MediaProjectionManager.class).getMediaProjection(Activity.RESULT_OK,data);
                if(projection==null)throw new IOException("MediaProjection denied");
                projection.registerCallback(new MediaProjection.Callback(){@Override public void onStop(){stopSelf();}},main);
                AudioPlaybackCaptureConfiguration capture=new AudioPlaybackCaptureConfiguration.Builder(projection)
                    .addMatchingUid(i.getIntExtra("uid",-1)).addMatchingUsage(AudioAttributes.USAGE_MEDIA)
                    .addMatchingUsage(AudioAttributes.USAGE_GAME).addMatchingUsage(AudioAttributes.USAGE_UNKNOWN).build();
                builder.setAudioPlaybackCaptureConfig(capture);
            }
            record=builder.build();
            if(record.getState()!=AudioRecord.STATE_INITIALIZED)throw new IOException("AudioRecord init failed");
            String key=i.getStringExtra("key");
            if(key==null||!key.matches("[0-9a-f]{32}"))throw new IOException("Invalid code");
            running=true;
            thread=new Thread(()->capture(key),"gravity-pcm");thread.start();
        }catch(Exception e){report(e);stopSelf();}
        return START_NOT_STICKY;
    }
    void report(Exception e){main.post(()->android.widget.Toast.makeText(this,"音声入力: "+e.getMessage(),android.widget.Toast.LENGTH_LONG).show());}
    void capture(String key){
        try{
            Socket s=new Socket();socket=s;
            s.connect(new InetSocketAddress("127.0.0.1",18768),3000);s.setTcpNoDelay(true);
            OutputStream out=s.getOutputStream();out.write(key.getBytes(StandardCharsets.US_ASCII));out.flush();
            AudioRecord r=record;r.startRecording();
            byte[] data=new byte[640];
            int silent=0;boolean warned=false;
            while(running){
                int len=r.read(data,0,data.length,AudioRecord.READ_BLOCKING);
                if(len<=0)throw new IOException("AudioRecord error "+len);
                boolean nonzero=false;for(int j=0;j<len;j++)if(data[j]!=0){nonzero=true;break;}
                silent=nonzero?0:silent+1;
                if(silent>250&&!warned){warned=true;report(new IOException("無音が続いています。取得制限の可能性があります。"));}
                out.write(data,0,len);
            }
        }catch(Exception e){if(running)report(e);}
        finally{main.post(()->stopSelf());}
    }
    @Override public void onDestroy(){
        running=false;
        try{if(socket!=null)socket.close();}catch(Exception ignored){}
        try{if(record!=null)record.stop();}catch(Exception ignored){}
        if(thread!=null)try{thread.join(800);}catch(InterruptedException ignored){}
        try{if(record!=null)record.release();}catch(Exception ignored){}
        if(projection!=null)projection.stop();
        stopForeground(STOP_FOREGROUND_REMOVE);super.onDestroy();
    }
}
