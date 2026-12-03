public class TicketSale {
    public static void main(String[] args) {
        TicketOffice office = new TicketOffice(); // 两个窗口共用这一个售票处
        Thread window1 = new Thread(() -> office.sellTickets(1));
        Thread window2 = new Thread(() -> office.sellTickets(2));
        window1.start();
        window2.start();
    }
}

class TicketOffice {
    private final char[] seats = {'A', 'B', 'C', 'D'};
    private final int totalTickets = 20 * seats.length;
    private final int[] firstWindows = {1, 2, 1, 2, 2, 2};
    private int index = 0; // 下一张票的编号，从 0 开始

    public void sellTickets(int window) {
        try {
            while (sellOne(window)) {
                // 每次卖完一张都会释放锁，然后再尝试卖下一张。
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }

    private int nextWindow() {
        if (index < firstWindows.length) {
            return firstWindows[index];
        }
        return (index - firstWindows.length) % 2 + 1; // 从 2C 起依次返回 1、2
    }

    private synchronized boolean sellOne(int window) throws InterruptedException {
        while (index < totalTickets && nextWindow() != window) {
            wait();
        }

        if (index == totalTickets) {
            return false;
        }

        int row = index / seats.length + 1;
        char seat = seats[index % seats.length];
        System.out.printf("窗口%d售出%d%c号票%n", window, row, seat);
        index++;
        notifyAll();
        return true;
    }
}