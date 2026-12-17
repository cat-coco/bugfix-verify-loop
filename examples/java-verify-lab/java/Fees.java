// Synthetic enterprise example. All amounts are integer cents.
final class Fees {
    static int preview(int cents, boolean corporate, boolean express) {
        return fee(cents, corporate, express);
    }

    static int settle(int cents, boolean corporate, boolean express) {
        return fee(cents, corporate, express);
    }

    private static int fee(int cents, boolean corporate, boolean express) {
        boolean waive = corporate && !express && cents > 10000;
        return waive ? 0 : 60;
    }
}
