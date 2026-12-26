package android.os;
import java.util.concurrent.LinkedBlockingQueue;
public class Handler {
    public static final LinkedBlockingQueue<Object[]> Q = new LinkedBlockingQueue<>();
    public static volatile int dikirim = 0;
    public boolean sendEmptyMessage(int what) { Message m = new Message(); m.what = what; return sendMessage(m); }
    public boolean sendMessage(Message m) { dikirim++; Q.add(new Object[]{this, m}); return true; }
    public Message obtainMessage(int what, Object obj) { Message m = new Message(); m.what = what; m.obj = obj; return m; }
    public void handleMessage(Message msg) {}
    /** Jalankan satu pesan (dipanggil dari "thread utama" tiruan). */
    public static boolean pumpSatu(long timeoutMs) throws InterruptedException {
        Object[] e = Q.poll(timeoutMs, java.util.concurrent.TimeUnit.MILLISECONDS);
        if (e == null) return false;
        ((Handler) e[0]).handleMessage((Message) e[1]);
        return true;
    }
}
