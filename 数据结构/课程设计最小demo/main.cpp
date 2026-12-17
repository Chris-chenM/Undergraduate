#include <iostream>
#include "SortingVisualizer.h"

int main(){
	//准备数据 
	SortingVisualizer visualizer;
	//获取数据 
	visualizer.inputData();	
	// 展示初始数组
	visualizer.printInitial();
	visualizer.print();
	visualizer.draw();
	// 执行排序
	visualizer.bubbleSort();
	// 展示结果
	visualizer.printResult();
} 
