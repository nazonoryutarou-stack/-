package jp.chollima.npu;
import android.app.*;
import android.content.*;
import android.os.*;
import android.widget.*;

public class MainActivity extends Activity {
    final Handler handler=new Handler(Looper.getMainLooper());
    TextView status;
    final Runnable tick=new Runnable(){public void run(){status.setText(NpuService.status);handler.postDelayed(this,500);}};
    @Override public void onCreate(Bundle state){
        super.onCreate(state);
        LinearLayout root=new LinearLayout(this);root.setOrientation(1);root.setPadding(36,48,36,36);
        TextView title=new TextView(this);title.setText("千里馬 / NPU音声認識");title.setTextSize(24);root.addView(title);
        TextView desc=new TextView(this);desc.setText("Qualcomm QNN HTP / SenseVoice\n端末内PCM専用。マイクは使用しません。");root.addView(desc);
        Button start=new Button(this);start.setText("NPUエンジンを起動");root.addView(start);
        Button stop=new Button(this);stop.setText("停止");root.addView(stop);
        status=new TextView(this);status.setTextIsSelectable(true);root.addView(status);
        setContentView(root);
        start.setOnClickListener(v->startForegroundService(new Intent(this,NpuService.class)));
        stop.setOnClickListener(v->stopService(new Intent(this,NpuService.class)));
    }
    @Override protected void onResume(){super.onResume();handler.post(tick);}
    @Override protected void onPause(){handler.removeCallbacks(tick);super.onPause();}
}