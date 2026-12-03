#include <iostream>
using namespace std;

void Difference(int A[], int n, int B[], int m, int C[], int &k) {
    int i = 0, j = 0;
    k = 0;
    while (i < n && j < m) {
        if (A[i] < B[j]) {
            C[k++] = A[i++];     
        } else if (A[i] > B[j]) {
            j++;                
        } else {                 
            i++;
            j++;
        }
    }
    while (i < n) {            
        C[k++] = A[i++];
    }
}

int main() {
    int A[] = {1, 3, 5, 7};
    int B[] = {1, 2, 4, 5, 9};
    int n = 4, m = 5;
    int C[10], k;

    Difference(A, n, B, m, C, k);

    for (int i = 0; i < k; i++)
        cout << C[i] << " ";
    cout << endl;  
}
