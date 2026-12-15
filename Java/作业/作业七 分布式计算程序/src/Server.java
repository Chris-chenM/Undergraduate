import java.io.*;
import java.math.BigDecimal;
import java.net.*;
import java.nio.file.*;
import java.util.*;
import javax.swing.*;

public class Server extends SumWindow {
    final JButton start = new JButton("启动");
    final JButton compute = new JButton("分布式计算");
    final JLabel connections = new JLabel();
    final java.util.List<Peer> peers = new ArrayList<>();
    int nextId;
    Round round;

    Server() {
        super("分布式求和服务器");
        controls.add(start);
        controls.add(compute);
        controls.add(connections);
        refresh();
        start.addActionListener(e -> {
            start.setEnabled(false);
            background(this::listen);
        });
        compute.addActionListener(e -> begin());
    }

    void refresh() {
        connections.setText("在线 " + peers.size() + " 台");
        compute.setEnabled(peers.size() >= 3 && round == null);
    }

    void listen() {
        try (ServerSocket listener = new ServerSocket(PORT)) {
            ui(() -> status.setText("正在监听端口 " + PORT));
            while (true) {
                Socket s = listener.accept();
                ui(() -> new Peer(s));
            }
        } catch (IOException ex) {
            ui(() -> {
                status.setText("监听失败：" + ex.getMessage());
                start.setEnabled(true);
            });
        }
    }

    static class Round {
        final Set<Peer> pending;
        boolean failed;
        BigDecimal total = BigDecimal.ZERO;
        Round(java.util.List<Peer> members) { pending = new HashSet<>(members); }
    }

    void begin() {
        java.util.List<Peer> members = List.copyOf(peers);
        Round task = new Round(members);
        round = task;
        refresh();
        status.setText("正在读取 MyParam.txt");
        background(() -> {
            try {
                List<String> rows = Files.readAllLines(Path.of("MyParam.txt"));
                ui(() -> distribute(task, members, rows));
            } catch (IOException ex) {
                ui(() -> {
                    round = null;
                    status.setText("读取 MyParam.txt 失败：" + ex.getMessage());
                    refresh();
                });
            }
        });
    }

    void distribute(Round task, List<Peer> members, List<String> rows) {
        if (round != task) return;
        status.setText("正在计算 " + rows.size() + " 行");
        int offset = 0;
        for (int i = 0; i < members.size(); i++) {
            Peer peer = members.get(i);
            int count = rows.size() / members.size() + (i < rows.size() % members.size() ? 1 : 0);
            List<String> part = rows.subList(offset, offset + count);
            offset += count;
            if (!peers.contains(peer)) continue;
            peer.count = count;
            progress(peer.bar, 0, count);
            background(() -> peer.send(part));
        }
    }

    void finish(Peer peer, BigDecimal value) {
        if (round == null || !round.pending.remove(peer)) return;
        if (value == null) round.failed = true;
        else round.total = round.total.add(value);
        if (round.pending.isEmpty()) {
            status.setText(round.failed ? "任务失败：客户端断开，请重新计算" :
                "完成计算　总和 " + round.total.toPlainString());
            round = null;
            refresh();
        }
    }

    class Peer {
        final Socket socket;
        final JLabel label = new JLabel("客户端 " + (++nextId));
        final JProgressBar bar = bar();
        int count;

        Peer(Socket socket) {
            this.socket = socket;
            peers.add(this);
            body.add(label);
            body.add(bar);
            body.revalidate();
            refresh();
            background(this::read);
        }

        void send(List<String> rows) {
            try {
                BufferedWriter out = writer(socket);
                line(out, Integer.toString(rows.size()));
                for (String row : rows) line(out, row);
                out.flush();
            } catch (IOException ex) { close(); }
        }

        void read() {
            try {
                BufferedReader in = reader(socket);
                String msg;
                while ((msg = in.readLine()) != null) {
                    if (msg.startsWith("P ")) {
                        int done = Integer.parseInt(msg.substring(2));
                        ui(() -> progress(bar, done, count));
                    } else if (msg.startsWith("R ")) {
                        BigDecimal result = new BigDecimal(msg.substring(2));
                        ui(() -> finish(this, result));
                    } else throw new IOException("未知消息");
                }
            } catch (IOException | NumberFormatException ex) {
                // 连接异常和正常断开使用相同的清理流程。
            } finally {
                close();
                ui(() -> {
                    peers.remove(this);
                    body.remove(label);
                    body.remove(bar);
                    body.revalidate();
                    body.repaint();
                    finish(this, null);
                    refresh();
                });
            }
        }

        void close() {
            try { socket.close(); } catch (IOException ignored) {}
        }
    }

    public static void main(String[] args) {
        ui(() -> new Server().setVisible(true));
    }
}
