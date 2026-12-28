package database;

import java.math.BigDecimal;
import java.sql.*;
import java.util.NoSuchElementException;
import java.util.Scanner;

public class TestDB {
    private static final String URL = "jdbc:postgresql://localhost:5432/student_db";
    private static final String USER = "postgres";

    public static void main(String[] args) {
        try (Scanner sc = new Scanner(System.in)) {
            Class.forName("org.postgresql.Driver");
            String password;
            if (System.console() != null) {
                password = new String(System.console().readPassword("请输入 PostgreSQL 密码："));
            } else {
                password = read(sc, "请输入 PostgreSQL 密码（输入时可见）：");
            }
            try (Connection conn = DriverManager.getConnection(URL, USER, password)) {
                System.out.println("PostgreSQL 连接成功！");
                while (true) {
                    System.out.println("\n---------- 学生信息管理系统 ----------");
                    System.out.println("0退出、1添加、2删除、3修改、4查询");
                    String choice = read(sc, "请选择功能(上述功能中前面的序号)：").trim();
                    try {
                        switch (choice) {
                            case "0":
                                System.out.println("已退出程序。");
                                return;
                            case "1": insertStudent(conn, sc); break;
                            case "2": deleteStudent(conn, sc); break;
                            case "3": updateStudent(conn, sc); break;
                            case "4": queryStudents(conn); break;
                            default: System.out.println("请输入 0 到 4 之间的序号。");
                        }
                    } catch (SQLException e) {
                        if ("23505".equals(e.getSQLState())) {
                            System.out.println("学号已存在，请使用其他学号。");
                        } else {
                            System.out.println("操作失败：" + e.getMessage());
                        }
                    }
                }
            }
        } catch (ClassNotFoundException e) {
            System.err.println("未找到 PostgreSQL JDBC 驱动。");
        } catch (SQLException e) {
            System.err.println("连接失败：" + e.getMessage());
        } catch (NoSuchElementException e) {
            System.out.println("输入结束。");
        }
    }

    private static String read(Scanner sc, String prompt) {
        System.out.print(prompt);
        System.out.flush();
        return sc.nextLine();
    }

    private static String text(Scanner sc, String label, int max) {
        while (true) {
            String value = read(sc, "请输入" + label + "：").trim();
            if (!value.isBlank() && value.length() <= max) return value;
            System.out.println(label + "不能为空，最多 " + max + " 个字符。");
        }
    }

    private static int age(Scanner sc) {
        while (true) {
            try {
                int value = Integer.parseInt(read(sc, "请输入年龄：").trim());
                if (value > 0) return value;
            } catch (NumberFormatException e) {
                // 输入不是整数，重新读取。
            }
            System.out.println("年龄必须是正整数。");
        }
    }

    private static BigDecimal score(Scanner sc) {
        while (true) {
            String s = read(sc, "请输入成绩：").trim();
            if (s.matches("[0-9]{1,3}(\\.[0-9]{1,2})?")) {
                BigDecimal value = new BigDecimal(s);
                if (value.compareTo(BigDecimal.valueOf(100)) <= 0) return value;
            }
            System.out.println("成绩范围为 0 到 100，最多两位小数。");
        }
    }

    // 添加和修改共用前五个参数，第六个参数是学号。
    private static void bindStudent(PreparedStatement ps, Scanner sc, String id) throws SQLException {
        ps.setString(1, text(sc, "姓名", 30));
        ps.setString(2, text(sc, "性别", 10));
        ps.setInt(3, age(sc));
        ps.setString(4, text(sc, "专业", 50));
        ps.setBigDecimal(5, score(sc));
        ps.setString(6, id);
    }

    private static boolean exists(Connection conn, String id) throws SQLException {
        try (PreparedStatement ps = conn.prepareStatement("SELECT 1 FROM student WHERE id = ?")) {
            ps.setString(1, id);
            try (ResultSet rs = ps.executeQuery()) {
                return rs.next();
            }
        }
    }

    private static void insertStudent(Connection conn, Scanner sc) throws SQLException {
        String id = text(sc, "学号", 20);
        if (exists(conn, id)) {
            System.out.println("学号已存在，请使用其他学号。");
            return;
        }
        String sql = "INSERT INTO student (name, gender, age, major, score, id) VALUES (?, ?, ?, ?, ?, ?)";
        try (PreparedStatement ps = conn.prepareStatement(sql)) {
            bindStudent(ps, sc, id);
            System.out.println(ps.executeUpdate() == 1 ? "添加成功。" : "未添加记录。");
        }
    }

    private static void deleteStudent(Connection conn, Scanner sc) throws SQLException {
        String id = text(sc, "要删除的学号", 20);
        if (!exists(conn, id)) {
            System.out.println("未找到该学号。");
            return;
        }
        if (!read(sc, "确认删除学号 " + id + "？输入 Y 确认，其他键取消：").trim().equalsIgnoreCase("Y")) {
            System.out.println("已取消删除。");
            return;
        }
        try (PreparedStatement ps = conn.prepareStatement("DELETE FROM student WHERE id = ?")) {
            ps.setString(1, id);
            System.out.println(ps.executeUpdate() == 1 ? "删除成功。" : "未找到该学号。");
        }
    }

    private static void updateStudent(Connection conn, Scanner sc) throws SQLException {
        String id = text(sc, "要修改的学号", 20);
        if (!exists(conn, id)) {
            System.out.println("未找到该学号。");
            return;
        }
        System.out.println("请重新输入该学生的五项信息，学号保持不变。");
        String sql = "UPDATE student SET name=?, gender=?, age=?, major=?, score=? WHERE id=?";
        try (PreparedStatement ps = conn.prepareStatement(sql)) {
            bindStudent(ps, sc, id);
            System.out.println(ps.executeUpdate() == 1 ? "修改成功。" : "未找到该学号。");
        }
    }

    private static void queryStudents(Connection conn) throws SQLException {
        String sql = "SELECT id, name, gender, age, major, score FROM student ORDER BY id";
        try (Statement stmt = conn.createStatement(); ResultSet rs = stmt.executeQuery(sql)) {
            System.out.println("---------- 当前学生列表 ----------");
            int count = 0;
            while (rs.next()) {
                System.out.printf("学号：%s 姓名：%s 性别：%s 年龄：%d 专业：%s 成绩：%.2f%n",
                        rs.getString("id"), rs.getString("name"), rs.getString("gender"),
                        rs.getInt("age"), rs.getString("major"), rs.getBigDecimal("score"));
                count++;
            }
            System.out.println("共 " + count + " 条记录。");
        }
    }
}
