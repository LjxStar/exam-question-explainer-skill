# 编程题

## 写法

- 先确认语言、版本、输入输出、方法签名、表结构和约束；题目未指定时采用主流稳定写法。
- `**答案：**` 单独一行，空一行后放代码。围栏从行首开始并标注语言，如 `java`、`sql`、`xml`、`python`、`bash`；代码块不放进列表、引用或表格。
- 多文件时，每个代码块前加一行加粗文件名，如 `**UserMapper.java**`，文件之间空一行。
- 补齐必要导入、类或接口声明、方法体、SQL 列名与表名；不用 `...` 省略关键逻辑，不编造题目未要求的框架代码。
- 注释只放在关键思路、非显然边界或框架约定处，每段代码 1 至 3 处；不逐行解释代码。
- `**解析：**` 写 2 至 4 句，说明思路、关键实现、边界条件与复杂度；不逐行复述代码。

## 范例

````markdown
### 1. 编写 Java 方法 `binarySearch(int[] nums, int target)`，在升序且元素不重复的数组 `nums` 中查找 `target`：找到返回其下标，找不到返回 `-1`。要求时间复杂度为 $O(\log n)$。

**答案：**

```java
public class BinarySearch {
    public static int binarySearch(int[] nums, int target) {
        if (nums == null || nums.length == 0) {
            return -1;
        }

        int left = 0;
        int right = nums.length - 1;
        while (left <= right) {
            // 避免 (left + right) 溢出
            int mid = left + (right - left) / 2;
            if (nums[mid] == target) {
                return mid;
            } else if (nums[mid] < target) {
                left = mid + 1;
            } else {
                right = mid - 1;
            }
        }
        return -1;
    }
}
```

**解析：** 维护闭区间 `[left, right]`：每次比较 `nums[mid]` 与 `target`，相等即返回，否则丢弃不可能包含目标的一半，因此时间复杂度为 $O(\log n)$、额外空间为 $O(1)$。循环条件必须是 `left <= right`，更新时跨过中点（`mid + 1`、`mid - 1`），否则可能死循环或漏掉边界元素；`mid = left + (right - left) / 2` 可避免大数组相加溢出。
````
