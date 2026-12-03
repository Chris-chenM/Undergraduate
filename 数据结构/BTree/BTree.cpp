#include <iostream>
#include <string>
#include <stack>
#include <queue>
#include <algorithm>
using namespace std;

struct BTNode{
	char data;
	BTNode* left;
	BTNode* right;
	BTNode(char d){
		data=d;
		left=right=NULL;
	}
}; 

class BTree{
	BTNode* root;
public:
	BTree(){
		root=NULL;
	}
	~BTree();
	void CreateBTree(string str);
	int Hight();
	int Heightl(BTNode* b);
	int Weight();
	int Weightl(BTNode* b);
	void DestoryBTree(BTNode* b);
	void PreOrderll(BTNode* b);
	void PreOrderl(BTree& bt);
	void InOrderll(BTNode* b);
	void InOrderl(BTree& bt);
	void PostOrderll(BTNode* b);
	void PostOrderl(BTree& bt);
	void LevelOrderl(BTree& bt);
}; 

void BTree::CreateBTree(string str){
	stack<BTNode*>st;
	BTNode* p;
	bool flag;
	int i=0;
	while(i<str.length()){
		switch(str[i]){
			case'(':
				st.push(p);
				flag=true;
				break;
			case')':
				st.pop();
				break;
			case',':
				flag=false;
				break;
			default:
				p=new BTNode(str[i]);
				if(root==NULL){
					root=p;
				}else if (!st.empty()) {
			    if (flag) {
			        st.top()->left = p;
			    }else{
			        st.top()->right = p;
			    }	
				}
				break;
		}
		i++;
	} 
}

//后序遍历求高度 
int BTree::Hight(){
	return Heightl(root); 
}
int BTree::Heightl(BTNode* b){
	if(b==NULL){
		return 0;
	}else{
		return max(Heightl(b->left),Heightl(b->right))+1; 
	}
}

//层次遍历求宽度
int BTree::Weight(){
	return Weightl(root); 
} 
int BTree::Weightl(BTNode* b){
	int maxw=0;
	int temp=0;
	if(b==NULL){
		return 0;
	}
	BTNode* p;
	queue<BTNode*>qu;
	qu.push(b);
	while(!qu.empty()){
		int temp = static_cast<int>(qu.size());
		maxw=max(maxw,temp);
        for (int i = 0; i < temp; i++) {
            BTNode* p = qu.front();
            qu.pop();
            if (p->left != NULL) {
                qu.push(p->left);
            }
            if (p->right != NULL) {
                qu.push(p->right);
            }
        }
	}
	return maxw;	
}
		


void BTree::DestoryBTree(BTNode* b){
	if(b!=NULL){
		DestoryBTree(b->left);
		DestoryBTree(b->right);
		delete b;
	}
} 

BTree::~BTree(){
	DestoryBTree(root);
	root=NULL; 
}

//先序遍历
void BTree::PreOrderll(BTNode* b){
	if(b!=NULL){
		cout<<b->data;
		PreOrderll(b->left);
		PreOrderll(b->right);
	}
} 
void BTree::PreOrderl(BTree& bt){
	PreOrderll(bt.root);
}
//中序遍历
void BTree::InOrderll(BTNode* b){
	if(b!=NULL){
		InOrderll(b->left); 
		cout<<b->data;
		InOrderll(b->right); 
	}
}
void BTree::InOrderl(BTree& bt){
	InOrderll(bt.root);
}
//后序遍历 
void BTree::PostOrderll(BTNode* b){
	if(b!=NULL){
		PostOrderll(b->left); 
		PostOrderll(b->right); 
		cout<<b->data;
	}
}
void BTree::PostOrderl(BTree& bt){
	PostOrderll(bt.root);
}
//层次遍历 
void BTree::LevelOrderl(BTree& bt){
	BTNode* p;
	queue<BTNode*>qu;
	qu.push(bt.root);
	while(!qu.empty()){
		p=qu.front();qu.pop();
		cout<<p->data;
		if(p->left!=NULL){
			qu.push(p->left);
		}
		if(p->right!=NULL){
			qu.push(p->right);
		}
	}
} 

int main() {
    BTree test;
    test.CreateBTree("C(p(l(u),s(p)),l(u(s),!))");

    test.PreOrderl(test);
    cout<<'\n';
    test.InOrderl(test);
    cout<<'\n';
    test.PostOrderl(test);
    cout<<'\n';
    test.LevelOrderl(test);
    cout<<'\n';
    cout<<"高度："<<test.Hight()<<'\n';
    cout<<"宽度："<<test.Weight()<<'\n';
}











