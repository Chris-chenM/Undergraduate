#include<iostream>
#include<vector>
#include<stack>
using namespace std;

template <typename T1, typename T2>
struct BSTNode											//BST结点类模板 
{
    T1 key;							        			//存放关键字,假设关键字为T1类型
    T2 data;                                 			//存放数据项,假设数据项为T2类型
    BSTNode* lchild;						   			//存放左孩子指针
    BSTNode* rchild;						   			//存放右孩子指针
    BSTNode(T1 k, T2 d)    								//构造方法
    {
        key = k;
        data = d;
        lchild = rchild = NULL;
    }
};
template <typename T1, typename T2>
class BSTClass								  			//BST类
{
public:
    BSTNode<T1, T2>* r;  								//BST根结点
    BSTNode<T1, T2>* f;    								//用于存放待删除结点的双亲结点
    BSTClass()                             				//构造方法
    {
        r = NULL;  						        		//BST根结点
        f = NULL;    						        		//用于存放待删除结点的双亲结点
    }
    ~BSTClass()											//析构函数
    {
        DestroyBTree(r);								//调用DestroyBTree()函数
        r = NULL;
    }
    void DestroyBTree(BSTNode<T1, T2>* b)				//释放所有的结点空间
    {
        if (b != NULL)
        {
            DestroyBTree(b->lchild);					//递归释放左子树
            DestroyBTree(b->rchild);					//递归释放右子树
            delete b;									//释放根结点
        }
    }
    
    //BST的基本运算算法
    void InsertBST(T1 k, T2 d)
	{
	    BSTNode<T1,T2>* p = r;
	    BSTNode<T1,T2>* f = NULL;
	
	    while (p != NULL)
	    {
	        f = p;
	
	        if (k < p->key)
	            p = p->lchild;
	        else if (k > p->key)
	            p = p->rchild;
	        else
	            return;
	    }
	
	    BSTNode<T1,T2>* s = new BSTNode<T1,T2>(k,d);
	
	    if (f == NULL)
	        r = s;
	    else if (k < f->key)
	        f->lchild = s;
	    else
	        f->rchild = s;
	}
        

    void CreateBST(vector<T1>& a, vector<T2>& b){
	    if (a.size() != b.size())
	        return;
	
	    for (int i = 0; i < a.size(); i++)
	    {
	        InsertBST(a[i], b[i]);
	    }
	} 
    
    bool DeleteBST(T1 k)					        	//删除关键字为k的结点
    {
   		f=NULL;
   		return _DeleteBST(r,k,-1);
    }
	bool _DeleteBST(BSTNode<T1,T2>* p, T1 k, int flag)
	{
	    if (p == NULL)
	        return false;
	
	    if (p->key == k)
	        return DeleteNode(p,f,flag);
	
	    f = p;
	
	    if (k < p->key)
	        return _DeleteBST(p->lchild,k,0);
	    else
	        return _DeleteBST(p->rchild,k,1);
	}
	bool DeleteNode(BSTNode<T1,T2>* p,
	                BSTNode<T1,T2>* f, int flag)
	{
	    BSTNode<T1,T2>* q;
	
	    if (p->rchild == NULL)
	    {
	        q = p->lchild;
	    }
	    else if (p->lchild == NULL)
	    {
	        q = p->rchild;
	    }
	    else
	    {
	        BSTNode<T1,T2>* parent = p;
	        BSTNode<T1,T2>* s = p->lchild;
	
	        while (s->rchild != NULL)
	        {
	            parent = s;
	            s = s->rchild;
	        }
	
	        p->key = s->key;
	        p->data = s->data;
	
	        if (parent == p)
	            parent->lchild = s->lchild;
	        else
	            parent->rchild = s->lchild;
	
	        delete s;
	        return true;
	    }
	
	    if (flag == -1)
	        r = q;
	    else if (flag == 0)
	        f->lchild = q;
	    else
	        f->rchild = q;
	
	    delete p;
	    return true;
	}
    
    void DispBST()						        		//输出BST的括号表示串(不含data)
    {
        _DispBST(r);
    }
    void  _DispBST(BSTNode<T1, T2>* p)           		//被DispBST方法调用
    {
        if (p != NULL)
        {
            cout << p->key;								//输出根结点值
            if (p->lchild != NULL || p->rchild != NULL)
            {
                cout << "(";   			    			//有孩子结点时才输出"("
                _DispBST(p->lchild);			    	//递归处理左子树
                if (p->rchild != NULL)
                    cout << ",";   		    			//有右孩子结点时才输出","
                _DispBST(p->rchild);			    	//递归处理右子树
                cout << ")";   			    			//有孩子结点时才输出")"
            }
        }
    }
    void DispBST1()						        		//输出BST的括号表示串(含data)
    {
        _DispBST1(r);
    }
    void  _DispBST1(BSTNode<T1, T2>* p)           		//被DispBST方法调用
    {
        if (p != NULL)
        {
            cout << p->key << "[" << p->data << "]";	//输出根结点值
            if (p->lchild != NULL || p->rchild != NULL)
            {
                cout << "(";   			    			//有孩子结点时才输出"("
                _DispBST1(p->lchild);			    	//递归处理左子树
                if (p->rchild != NULL)
                    cout << ",";   		    			//有右孩子结点时才输出","
                _DispBST1(p->rchild);			    	//递归处理右子树
                cout << ")";   			    			//有孩子结点时才输出")"
            }
        }
    }


	void deleteMin()
	{
	    BSTNode<T1,T2>* p = r;
	    BSTNode<T1,T2>* f = NULL;
	
	    if (p == NULL)
	        return;
	
	    while (p->lchild != NULL)
	    {
	        f = p;
	        p = p->lchild;
	    }
	
	    if (f == NULL)
	        r = p->rchild;
	    else
	        f->lchild = p->rchild;
	
	    delete p;
	}

    int findKsmaller(T1 k)
	{
	    BSTNode<T1,T2>* p = r;
	    stack<BSTNode<T1,T2>*> st;
	    int num = 0;
	    while (p != NULL || !st.empty())
	    {
	        while (p != NULL)
	        {
	            st.push(p);
	            p = p->lchild;
	        }
	
	        p = st.top();
	        st.pop();	
	        if (p->key < k)
	            num++;
	        else
	            return num;
	
	        p = p->rchild;
	    }
	    return num;
	}

	void exchange()
	{
	    exchange(r);
	}

	void exchange(BSTNode<T1,T2>* p)
	{
	    if (p == NULL)
	        return;
	
	    BSTNode<T1,T2>* temp = p->lchild;
	    p->lchild = p->rchild;
	    p->rchild = temp;
	
	    exchange(p->lchild);
	    exchange(p->rchild);
	}
};
