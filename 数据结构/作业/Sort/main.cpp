#include<iostream>
#include<stdio.h>
#include<vector>
#include<string>
#include<algorithm>
#include"LinkList.cpp"
using namespace std;

void swap(int &a, int &b)
{
    int temp = a;
    a = b;
    b = temp;
}
void disp(vector<int> &R, int low, int high)
{
	for (int i = low; i <= high; i++)
		printf("%d ", R[i]);
	printf("\n");
}
void disp2(LinkList<int> &L)
{
	LinkNode<int> *p = L.head->next;
	while (p != NULL){
		printf("%d ", p->data);
		p = p->next;
	}
	printf("\n");
}

void ShowPass(vector<int> &R, int pass)
{
    cout << "第" << pass << "趟：";
    disp(R, 0, (int)R.size() - 1);
}

// 1. 直接插入排序
void InsertSort(vector<int> &R, int n)
{
    for (int i = 1; i < n; i++)
    {
        int temp = R[i], j = i - 1;
        while (j >= 0 && R[j] > temp)
        {
            R[j + 1] = R[j];
            j--;
        }
        R[j + 1] = temp;
        ShowPass(R, i);
    }
}

// 2. 希尔排序：对间隔为 d 的元素做插入排序
void ShellSort(vector<int> &R, int n)
{
    int pass = 0;
    for (int d = n / 2; d > 0; d /= 2)
    {
        for (int i = d; i < n; i++)
        {
            int temp = R[i], j = i - d;
            while (j >= 0 && R[j] > temp)
            {
                R[j + d] = R[j];
                j -= d;
            }
            R[j + d] = temp;
        }
        cout << "增量 " << d << "，";
        ShowPass(R, ++pass);
    }
}

// 3. 交换排序（冒泡排序）
void BubbleSort(vector<int> &R, int n)
{
    for (int i = 0; i < n - 1; i++)
    {
        bool is_change = false;
        for (int j = 0; j < n - i - 1; j++)
        {
            if (R[j] > R[j + 1])
            {
                swap(R[j], R[j + 1]);
                is_change = true;
            }
        }
        ShowPass(R, i + 1);
        if (!is_change) break;
    }
}

// 4. 快速排序：以区间首元素为基准，返回它的最终位置
int Partition(vector<int> &R, int s, int t)
{
    int base = R[s], i = s, j = t;
    while (i < j)
    {
        while (i < j && R[j] >= base) j--;
        while (i < j && R[i] <= base) i++;
        if (i < j) swap(R[i], R[j]);
    }
    swap(R[s], R[j]);
    return j;
}

void QuickSortRec(vector<int> &R, int s, int t, int &pass)
{
    if (s >= t) return;
    int k = Partition(R, s, t);
    cout << "基准 " << R[k] << "，";
    ShowPass(R, ++pass);
    QuickSortRec(R, s, k - 1, pass);
    QuickSortRec(R, k + 1, t, pass);
}

void QuickSort(vector<int> &R, int n)
{
    int pass = 0;
    QuickSortRec(R, 0, n - 1, pass);
}

// 5. 简单选择排序
void SelectSort(vector<int> &R, int n)
{
    for (int i = 0; i < n - 1; i++)
    {
        int minj = i;
        for (int j = i + 1; j < n; j++)
            if (R[j] < R[minj]) minj = j;
        if (minj != i) swap(R[i], R[minj]);
        ShowPass(R, i + 1);
    }
}

// 6. 堆排序：从 low 开始向下调整，high 为堆的最后一个下标
void Sift(vector<int> &R, int low, int high)
{
    int i = low, j = 2 * i + 1;
    int temp = R[i];
    while (j <= high)
    {
        if (j < high && R[j] < R[j + 1]) j++;
        if (temp >= R[j]) break;
        R[i] = R[j];
        i = j;
        j = 2 * i + 1;
    }
    R[i] = temp;
}

void HeapSort(vector<int> &R, int n)
{
    for (int i = n / 2 - 1; i >= 0; i--)
        Sift(R, i, n - 1);
    cout << "初始大根堆：";
    disp(R, 0, n - 1);

    for (int i = n - 1; i > 0; i--)
    {
        swap(R[0], R[i]);
        Sift(R, 0, i - 1);
        ShowPass(R, n - i);
    }
}

// 7. 归并排序：合并 [low, mid] 和 [mid + 1, high]
void Merge(vector<int> &R, int low, int mid, int high, vector<int> &temp)
{
    int i = low, j = mid + 1, k = low;
    while (i <= mid && j <= high)
    {
        if (R[i] <= R[j]) temp[k++] = R[i++];
        else temp[k++] = R[j++];
    }
    while (i <= mid) temp[k++] = R[i++];
    while (j <= high) temp[k++] = R[j++];
    for (k = low; k <= high; k++) R[k] = temp[k];
}

void MergePass(vector<int> &R, int length, vector<int> &temp)
{
    int n = (int)temp.size();
    for (int low = 0; low + length < n; low += 2 * length)
    {
        int mid = low + length - 1;
        int high = min(mid + length, n - 1);
        Merge(R, low, mid, high, temp);
    }
}

void MergeSort(vector<int> &R, int n)
{
    vector<int> temp(n);
    int pass = 0;
    for (int length = 1; length < n; length *= 2)
    {
        MergePass(R, length, temp);
        ShowPass(R, ++pass);
    }
}

// 8. 基数排序：处理非负整数，d 为最大位数，r 为基数
void RadixSort(LinkList<int> &L, int d, int r)
{
    long long place = 1;
    for (int i = 0; i < d; i++)
    {
        vector<LinkNode<int> *> first(r, NULL), last(r, NULL);
        LinkNode<int> *p = L.head->next;
        L.head->next = NULL;
        // 分配：尾插到对应的桶，保留同一桶内的相对顺序
        while (p != NULL)
        {
            LinkNode<int> *next = p->next;
            p->next = NULL;
            int digit = (p->data / place) % r;
            if (first[digit] == NULL) first[digit] = p;
            else last[digit]->next = p;
            last[digit] = p;
            p = next;
        }

        // 收集：依次连接所有非空桶
        LinkNode<int> *tail = L.head;
        for (int j = 0; j < r; j++)
        {
            if (first[j] == NULL) continue;
            tail->next = first[j];
            tail = last[j];
        }
        cout << "第" << i + 1 << "趟：";
        disp2(L);
        if (i + 1 < d) place *= r;
    }
}

int main()
{
    vector<int> tests[] = {
        {0, 1, 2, 3, 4, 5, 6, 7, 8, 9},
        {9, 8, 7, 6, 5, 4, 3, 2, 1, 0},
        {27, 53, 14, 68, 3, 91, 5, 72, 2, 0, 46}
    };
    string order[] = {"正序", "逆序", "随机序"};
    typedef void (*FunctionPointer)(vector<int> &, int);
    FunctionPointer functions[] = {InsertSort, ShellSort, BubbleSort, QuickSort,
                                   SelectSort, HeapSort, MergeSort};
    string SortName[] = {"直接插入排序", "希尔排序", "冒泡排序", "快速排序",
                         "简单选择排序", "堆排序", "归并排序"};

    for (int t = 0; t < 3; t++)
    {
        cout << "\n========== " << order[t] << "测试 ==========\n";
        int n = (int)tests[t].size();
        for (int i = 0; i < 7; i++)
        {
            vector<int> R = tests[t];  // 每次从原始序列开始
            cout << "\n" << SortName[i] << "\n排序前：";
            disp(R, 0, n - 1);
            functions[i](R, n);
            cout << "排序后：";
            disp(R, 0, n - 1);
        }

        LinkList<int> L;
        L.CreateListR(tests[t].data(), n);  // 尾插法保持输入顺序
        int d = 1;
        for (int x = *max_element(tests[t].begin(), tests[t].end()); x >= 10; x /= 10)
            d++;
        cout << "\n基数排序\n排序前：";
        disp2(L);
        RadixSort(L, d, 10);
        cout << "排序后：";
        disp2(L);
    }
    return 0;
}
