package junit.framework;
/** Stub minimal TestCase (hanya untuk menjalankan tes di lingkungan tanpa Gradle/JUnit). */
public abstract class TestCase {
    public static void fail(String m) { throw new AssertionError(m); }
    public static void assertTrue(boolean c) { if (!c) fail("assertTrue gagal"); }
    public static void assertTrue(String m, boolean c) { if (!c) fail(m); }
    public static void assertFalse(boolean c) { if (c) fail("assertFalse gagal"); }
    public static void assertFalse(String m, boolean c) { if (c) fail(m); }
    public static void assertEquals(int a, int b) { if (a != b) fail("expected " + a + " but was " + b); }
    public static void assertEquals(long a, long b) { if (a != b) fail("expected " + a + " but was " + b); }
    public static void assertEquals(String m, long a, long b) { if (a != b) fail(m + ": expected " + a + " but was " + b); }
    public static void assertEquals(Object a, Object b) { if (a == null ? b != null : !a.equals(b)) fail("expected " + a + " but was " + b); }
    public static void assertNotNull(Object o) { if (o == null) fail("null"); }
    protected void setUp() throws Exception {}
    protected void tearDown() throws Exception {}
}
