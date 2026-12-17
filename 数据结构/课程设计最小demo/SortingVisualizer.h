#pragma once

#include <vector> 
#include <string>

class SortingVisualizer{
	private:
		std::vector<int> a;
		int compareCount=0;
		int swapCount=0; 
		std::string statusLine;
	public:
		void inputData();
		void print() const;
		int getCompareCount() const;
		int getSwapCount() const;
		void bubbleSort();	
		void printInitial() const;
		void printResult() const;	
		void draw() const;
		void drawTitle() const;
		void drawArray() const;
		void drawOutput() const;
		void show() const;
};
