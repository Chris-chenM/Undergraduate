import java.awt.*;
import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import javax.swing.*;
import javax.swing.border.EmptyBorder;

abstract class SumWindow extends JFrame {
    static final int PORT = 8888;
    final JPanel body = new JPanel();
    final JLabel status = new JLabel("等待操作");
    final JPanel controls = new JPanel(new FlowLayout(FlowLayout.LEFT, 6, 0));

    SumWindow(String title) {
        super(title);
        setDefaultCloseOperation(EXIT_ON_CLOSE);
        JPanel page = new JPanel(new BorderLayout(8, 12));
        page.setBorder(new EmptyBorder(12, 16, 12, 16));
        JLabel heading = new JLabel(title);
        heading.setFont(heading.getFont().deriveFont(Font.BOLD, 20f));
        JPanel top = new JPanel(new BorderLayout(0, 10));
        top.add(heading, BorderLayout.NORTH);
        top.add(controls, BorderLayout.SOUTH);
        body.setLayout(new BoxLayout(body, BoxLayout.Y_AXIS));
        page.add(top, BorderLayout.NORTH);
        page.add(new JScrollPane(body), BorderLayout.CENTER);
        page.add(status, BorderLayout.SOUTH);
        setContentPane(page);
        setSize(500, 285);
        setLocationByPlatform(true);
    }

    static JProgressBar bar() {
        JProgressBar bar = new JProgressBar();
        bar.setStringPainted(true);
        bar.setMaximumSize(new Dimension(Integer.MAX_VALUE, 24));
        bar.setAlignmentX(Component.LEFT_ALIGNMENT);
        bar.setString("等待任务");
        return bar;
    }

    static BufferedReader reader(Socket s) throws IOException {
        return new BufferedReader(new InputStreamReader(s.getInputStream(), StandardCharsets.UTF_8));
    }

    static BufferedWriter writer(Socket s) throws IOException {
        return new BufferedWriter(new OutputStreamWriter(s.getOutputStream(), StandardCharsets.UTF_8));
    }

    static void line(BufferedWriter out, String value) throws IOException {
        out.write(value);
        out.newLine();
    }

    static void background(Runnable action) {
        Thread thread = new Thread(action);
        thread.setDaemon(true);
        thread.start();
    }

    static void ui(Runnable action) { SwingUtilities.invokeLater(action); }

    static void progress(JProgressBar bar, int done, int total) {
        bar.setMinimum(0);
        bar.setMaximum(total);
        bar.setValue(done);
        bar.setString(done + " / " + total);
    }
}

