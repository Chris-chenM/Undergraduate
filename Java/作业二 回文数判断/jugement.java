import java.util.Scanner;

public class jugement {
    public static boolean isPalindrome(int n) {
        int original=n;
        int reversed=0;
        while (n != 0) {
            reversed=reversed*10+n%10;
            n=n/10;
        }
        return original == reversed;
    }
    public static void main(String[] args) {
        Scanner scan = new Scanner(System.in);


        if (scan.hasNextInt()) {
            int num = scan.nextInt();
            if(num>99999||num<1){
                System.out.println(num+"超出范围了");
                return;
            }
            if (isPalindrome(num)) {
                System.out.println(num+"是回文数");
            } else {
                System.out.println(num+"不是回文数");
            }
        } else {
            String bad = scan.next();
            System.out.println(bad+"不是一个数");
        }

        scan.close();
    }
}
