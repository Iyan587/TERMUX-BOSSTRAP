package com.destian.termux.terminal;
import java.util.concurrent.CountDownLatch;
/** Stub: "proses" = echo; fd = ujung FIFO O_RDWR yang diatur uji (loopback input -> output). */
public class JNI {
    public static volatile int FD = -1;
    public static volatile CountDownLatch KELUAR = new CountDownLatch(1);
    public static int createSubprocess(String cmd, String cwd, String[] args, String[] envVars, int[] processId, int rows, int columns, int cellWidth, int cellHeight) { processId[0] = 4242; return FD; }
    public static void setPtyWindowSize(int fd, int rows, int cols, int cw, int ch) {}
    public static int waitFor(int processId) { try { KELUAR.await(); } catch (InterruptedException e) {} return 0; }
    public static void close(int fd) {}
}
