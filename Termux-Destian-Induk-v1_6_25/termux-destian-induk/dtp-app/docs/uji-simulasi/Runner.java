import java.lang.reflect.Method;
public class Runner {
    public static void main(String[] a) throws Exception {
        int ok = 0, gagal = 0;
        for (String nama : a) {
            Class<?> c = Class.forName(nama);
            for (Method m : c.getDeclaredMethods()) {
                if (!m.getName().startsWith("test") || m.getParameterCount() != 0) continue;
                Object o = c.getDeclaredConstructor().newInstance();
                long t = System.nanoTime();
                try {
                    panggilJikaAda(o, "setUp"); // seperti JUnit 3: setUp -> tes -> tearDown
                    try { m.setAccessible(true); m.invoke(o); }
                    finally { panggilJikaAda(o, "tearDown"); }
                    ok++; System.out.printf("LULUS  %s.%s (%d ms)%n", c.getSimpleName(), m.getName(), (System.nanoTime() - t) / 1000000); }
                catch (java.lang.reflect.InvocationTargetException e) { gagal++; System.out.printf("GAGAL  %s.%s: %s%n", c.getSimpleName(), m.getName(), e.getCause()); e.getCause().printStackTrace(System.out); }
            }
        }
        System.out.println("TOTAL lulus=" + ok + " gagal=" + gagal);
        System.exit(gagal == 0 ? 0 : 1);
    }

    private static void panggilJikaAda(Object o, String nama) throws Exception {
        for (Class<?> k = o.getClass(); k != null; k = k.getSuperclass()) {
            try {
                Method m = k.getDeclaredMethod(nama);
                m.setAccessible(true);
                m.invoke(o);
                return;
            } catch (NoSuchMethodException lanjut) { /* cari di kelas induk */ }
        }
    }
}
