import java.io.*;
import java.math.BigDecimal;
import java.net.*;
import javax.swing.*;

public class Client extends SumWindow {
    final JTextField host = new JTextField("127.0.0.1", 12);
    final JButton connect = new JButton("连接");
    final JProgressBar progress = bar();

    Client(String title) {
        super(title);
        controls.add(new JLabel("服务器"));
        controls.add(host);
        controls.add(connect);
        body.add(new JLabel("本机计算进度"));
        body.add(progress);
        connect.addActionListener(e -> {
            String address = host.getText().trim();
            connect.setEnabled(false);
            status.setText("正在连接…");
            background(() -> receive(address));
        });
    }

    void receive(String address) {
        try (Socket socket = new Socket()) {
            socket.connect(new InetSocketAddress(address, PORT), 5000);
            BufferedReader in = reader(socket);
            BufferedWriter out = writer(socket);
            ui(() -> status.setText("已连接，等待任务"));
            String header;
            while ((header = in.readLine()) != null) {
                int count = Integer.parseInt(header);
                ui(() -> {
                    status.setText("正在逐行求和");
                    progress(progress, 0, count);
                });
                BigDecimal sum = BigDecimal.ZERO;
                for (int i = 1; i <= count; i++) {
                    String row = in.readLine();
                    if (row == null) throw new EOFException("任务传输中断");
                    int pos = row.indexOf('=');
                    if (pos < 1) throw new IOException("第 " + i + " 行缺少变量名或等号");
                    sum = sum.add(new BigDecimal(row.substring(pos + 1).trim()));
                    // 合并刷新，避免大文件产生过多窗口事件。
                    if (i % 512 == 0 || i == count) {
                        int done = i;
                        ui(() -> progress(progress, done, count));
                        line(out, "P " + done);
                        out.flush();
                    }
                }
                String result = sum.toPlainString();
                line(out, "R " + result);
                out.flush();
                ui(() -> status.setText("完成计算任务　小计 " + result));
            }
            throw new EOFException("服务器已断开");
        } catch (Exception ex) {
            ui(() -> {
                status.setText("连接结束：" + ex.getMessage());
                connect.setEnabled(true);
            });
        }
    }

    public static void main(String[] args) {
        ui(() -> new Client("求和客户端").setVisible(true));
    }
}
