#include "Queue.cpp"

Queue<int> YANGHVI(int n);

int main()
{
    Queue<int> q, t;

    q = YANGHVI(10);

    cout << "\nThe resultant Queue------\n";

    t = q;
    t.display();

    return 0;
}

Queue<int> YANGHVI(int n)
{
    Queue<int> q;

    q.push(1);
    q.push(1);

    int s = 0, t;

    for (int i = 1; i <= n; i++)
    {
        cout << endl;

        s = 0;
        q.push(0);           

        for (int j = 1; j <= i + 2; j++)
        {
            q.pop(t);         

            if (j != i + 2)   
                cout << t << ' ';

            q.push(s + t);  
            s = t;
        }
    }

    cout << endl;
    return q;
}
