package local.chollima.gravity;
import android.Manifest;
import android.app.Activity;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.media.projection.MediaProjectionManager;
import android.os.Bundle;
import android.text.InputType;
import android.widget.*;

public class MainActivity extends Activity {
    EditText key, uid;
    String pendingKey;
    int pendingUid;
    @Override public void onCreate(Bundle b) {
        super.onCreate(b);
        LinearLayout box=new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);box.setPadding(24,24,24,24);
        TextView hint=new TextView(this);
        hint.setText("千里馬・GRAVITYライブ音声入力\nTermuxで受信を開始して接続コードを入力。内部音声は指定UIDのみ。通話音声や自分のマイクは取得できないことがあります。別端末マイクは配信用とは別のAndroid端末で使用してください。");
        box.addView(hint);
        key=new EditText(this);key.setHint("32桁の接続コード");key.setSingleLine(true);box.addView(key);
        uid=new EditText(this);uid.setHint("GRAVITYのUID（内部音声のみ）");uid.setInputType(InputType.TYPE_CLASS_NUMBER);box.addView(uid);
        Button playback=new Button(this);playback.setText("内部音声の取得を開始");box.addView(playback);
        playback.setOnClickListener(v->begin(false));
        Button mic=new Button(this);mic.setText("別端末マイクで開始");box.addView(mic);
        mic.setOnClickListener(v->begin(true));
        Button stop=new Button(this);stop.setText("停止");box.addView(stop);stop.setOnClickListener(v->stopService(new Intent(this,CaptureService.class)));
        setContentView(box);
        if(checkSelfPermission(Manifest.permission.RECORD_AUDIO)!=PackageManager.PERMISSION_GRANTED)
            requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO},2);
    }
    void begin(boolean mic) {
        if(checkSelfPermission(Manifest.permission.RECORD_AUDIO)!=PackageManager.PERMISSION_GRANTED) {
            requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO},2);return;
        }
        pendingKey=key.getText().toString().trim();
        if(!pendingKey.matches("[0-9a-f]{32}")){key.setError("接続コードを確認");return;}
        if(mic){launch(true,null);return;}
        try{pendingUid=Integer.parseInt(uid.getText().toString());if(pendingUid<10000)throw new Exception();}
        catch(Exception e){uid.setError("対象アプリのUIDが必要");return;}
        startActivityForResult(getSystemService(MediaProjectionManager.class).createScreenCaptureIntent(),1);
    }
    @Override protected void onActivityResult(int request,int result,Intent data) {
        super.onActivityResult(request,result,data);
        if(request==1&&result==RESULT_OK&&data!=null)launch(false,data);
    }
    void launch(boolean mic,Intent data){
        Intent i=new Intent(this,CaptureService.class);
        i.putExtra("key",pendingKey);i.putExtra("uid",pendingUid);i.putExtra("mic",mic);
        if(data!=null)i.putExtra("projection",data);
        startForegroundService(i);
        Toast.makeText(this,"音声入力を開始。Termuxの表示を確認してください。",Toast.LENGTH_LONG).show();
    }
}
