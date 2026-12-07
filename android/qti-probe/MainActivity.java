package jp.chollima.qtiprobe;

import android.Manifest;
import android.app.Activity;
import android.content.ComponentName;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.media.AudioFormat;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.ParcelFileDescriptor;
import android.os.SystemClock;
import android.speech.RecognitionListener;
import android.speech.RecognizerIntent;
import android.speech.SpeechRecognizer;
import android.util.Log;
import android.view.View;
import android.widget.*;
import java.io.*;
import java.util.ArrayList;

public class MainActivity extends Activity {
    private static final ComponentName QTI=new ComponentName("com.qualcomm.qti.voiceai.speech",
        "com.qualcomm.qti.voiceai.speech.SpeechRecognitionService");
    private SpeechRecognizer recognizer;
    private ParcelFileDescriptor source;
    private TextView report;
    private Spinner lang;
    private Button mic, sample, stop;
    private boolean busy, pendingSample;
    private int serial;
    private long started;
    private final Handler handler=new Handler(Looper.getMainLooper());

    @Override public void onCreate(Bundle b) {
        super.onCreate(b);
        LinearLayout box=new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        int pad=(int)(24*getResources().getDisplayMetrics().density);
        box.setPadding(pad,pad,pad,pad);
        TextView title=new TextView(this);
        title.setText("千里馬 / Qualcomm ASR 検証");
        title.setTextSize(23); box.addView(title);
        TextView desc=new TextView(this);
        desc.setText("既定の音声認識サービスは変更しません。\nQualcommサービスを直接指定します。オフライン確認は機内モードで実施してください。\n音声ファイル試験では、サービスが入力指定に非対応の場合マイクに切り替わることがあります。周囲を静かにしてください。");
        box.addView(desc);
        lang=new Spinner(this);
        lang.setAdapter(new ArrayAdapter<String>(this,android.R.layout.simple_spinner_dropdown_item,new String[]{"ja-JP","ko-KR","en-US"}));
        box.addView(lang);
        mic=new Button(this); mic.setText("マイクで認識"); box.addView(mic);
        sample=new Button(this); sample.setText("日本語サンプル音声を入力"); box.addView(sample);
        stop=new Button(this); stop.setText("認識終了"); stop.setEnabled(false); box.addView(stop);
        ScrollView scroll=new ScrollView(this);
        report=new TextView(this); report.setTextIsSelectable(true); report.setTextSize(15);
        scroll.addView(report); box.addView(scroll,new LinearLayout.LayoutParams(-1,0,1));
        setContentView(box);
        mic.setOnClickListener(v->permission(false)); sample.setOnClickListener(v->permission(true));
        stop.setOnClickListener(v->{if(recognizer!=null)recognizer.stopListening();});
        try {
            getPackageManager().getServiceInfo(QTI,0);
            line("Qualcommサービスを検出");
        } catch(Exception e) {line("サービス未検出: "+e);}
    }
    private void line(String text){report.append(text+"\n");}
    private void event(String text){line(text);Log.i("ChollimaQtiProbe",text);}
    private void permission(boolean isSample) {
        if(busy)return;
        pendingSample=isSample;
        if(checkSelfPermission(Manifest.permission.RECORD_AUDIO)!=PackageManager.PERMISSION_GRANTED){
            requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO},1);return;
        }
        begin(isSample);
    }
    @Override public void onRequestPermissionsResult(int code,String[] p,int[] r){
        super.onRequestPermissionsResult(code,p,r);
        if(code==1&&r.length>0&&r[0]==PackageManager.PERMISSION_GRANTED)begin(pendingSample);
        else line("マイク権限が必要です");
    }
    private void begin(boolean isSample){
        if(busy)return;
        busy=true;mic.setEnabled(false);sample.setEnabled(false);lang.setEnabled(false);stop.setEnabled(true);
        final int id=++serial;
        report.setText("");started=SystemClock.elapsedRealtime();
        try{
            recognizer=SpeechRecognizer.createSpeechRecognizer(this,QTI);
            recognizer.setRecognitionListener(new RecognitionListener(){
                public void onReadyForSpeech(Bundle b){if(id==serial)event("READY "+elapsed()+" ms");}
                public void onBeginningOfSpeech(){if(id==serial)event("BEGIN "+elapsed()+" ms");}
                public void onRmsChanged(float v){}
                public void onBufferReceived(byte[] b){}
                public void onEndOfSpeech(){if(id==serial)event("END "+elapsed()+" ms");}
                public void onError(int error){if(id==serial){event("ERROR "+error+" / "+elapsed()+" ms");finishRun();}}
                public void onResults(Bundle b){if(id==serial){showResult("RESULT",b);finishRun();}}
                public void onPartialResults(Bundle b){if(id==serial)showResult("PARTIAL",b);}
                public void onEvent(int t,Bundle b){}
                public void onSegmentResults(Bundle b){if(id==serial)showResult("SEGMENT",b);}
                public void onEndOfSegmentedSession(){if(id==serial){event("SEGMENT END");finishRun();}}
            });
            Intent i=new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH);
            i.putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL,RecognizerIntent.LANGUAGE_MODEL_FREE_FORM);
            i.putExtra(RecognizerIntent.EXTRA_LANGUAGE,isSample?"ja-JP":lang.getSelectedItem().toString());
            i.putExtra(RecognizerIntent.EXTRA_PREFER_OFFLINE,true);
            i.putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS,true);
            if(isSample){
                File f=new File(getCacheDir(),"ja.pcm");
                try(InputStream in=getAssets().open("ja.pcm");OutputStream out=new FileOutputStream(f)){
                    byte[] buf=new byte[8192];int n;while((n=in.read(buf))!=-1)out.write(buf,0,n);
                }
                source=ParcelFileDescriptor.open(f,ParcelFileDescriptor.MODE_READ_ONLY);
                i.putExtra(RecognizerIntent.EXTRA_AUDIO_SOURCE,source);
                i.putExtra(RecognizerIntent.EXTRA_AUDIO_SOURCE_CHANNEL_COUNT,1);
                i.putExtra(RecognizerIntent.EXTRA_AUDIO_SOURCE_ENCODING,AudioFormat.ENCODING_PCM_16BIT);
                i.putExtra(RecognizerIntent.EXTRA_AUDIO_SOURCE_SAMPLING_RATE,16000);
                event("FILE / PCM16 mono 16000 Hz / "+f.length()+" bytes");
                line("期待する文: うちの中学は弁当制で……");
            }else event("MIC / "+lang.getSelectedItem());
            recognizer.startListening(i);
            handler.postDelayed(()->{if(id==serial&&busy){event("TIMEOUT");finishRun();}},45000);
        }catch(Exception e){event("START ERROR "+e.getClass().getSimpleName()+": "+e.getMessage());finishRun();}
    }
    private long elapsed(){return SystemClock.elapsedRealtime()-started;}
    private void showResult(String label,Bundle b){
        ArrayList<String> results=b.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION);
        event(label+" "+elapsed()+" ms / "+(results==null?0:results.size())+" candidates");
        if(results!=null)for(String s:results)line(s);
    }
    private void finishRun(){
        ++serial;busy=false;handler.removeCallbacksAndMessages(null);
        if(recognizer!=null){recognizer.destroy();recognizer=null;}
        if(source!=null){try{source.close();}catch(IOException ignored){}source=null;}
        mic.setEnabled(true);sample.setEnabled(true);lang.setEnabled(true);stop.setEnabled(false);
    }
    @Override protected void onStop(){super.onStop();if(busy){event("Activity stopped");finishRun();}}
    @Override protected void onDestroy(){if(busy)finishRun();super.onDestroy();}
}