#include <iostream>
using namespace std;

#define MAXSIZE 100

struct SqList
{
    int data[MAXSIZE];
    int length;
};

void Intersection(SqList A, SqList B, SqList &C)
{
    int k = 0;

    for (int i = 0; i < A.length; i++)
    {
        for (int j = 0; j < B.length; j++)
        {
            if (A.data[i] == B.data[j])
            {
                C.data[k] = A.data[i];
                k++;
                break;
            }
        }
    }

    C.length = k;
}

int main()
{
    SqList A = {{1, 3, 2}, 3};
    SqList B = {{5, 1, 4, 2}, 4};
    SqList C;

    Intersection(A, B, C);

    cout << "C = (";
    for (int i = 0; i < C.length; i++)
    {
        cout << C.data[i];

        if (i != C.length - 1)
            cout << ",";
    }
    cout << ")" << endl;

    return 0;
}
