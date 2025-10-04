import pandas as pd
import numpy as np
from collections import defaultdict, Counter
import random

class InventoryAssignmentSystem:
    def __init__(self):
        self.schedule_df = None
        self.brand_df = None
        self.assignment_plan = []
        
    def load_data(self, schedule_file, brand_file):
        """加载班表和品牌数据"""
        # 加载班表数据
        self.schedule_df = pd.read_excel(schedule_file, sheet_name='班表', header=1)
        
        # 加载品牌数据
        self.brand_df = pd.read_excel(brand_file, sheet_name='Sheet1')
        
        print(f"班表数据加载成功: {len(self.schedule_df)} 行")
        print(f"品牌数据加载成功: {len(self.brand_df)} 行")
        
    def extract_a_shift_personnel(self, start_date='1900-01-05', end_date='1900-01-25'):
        """提取A班人员并制定分配计划"""
        # 获取日期列
        date_columns = self.schedule_df.columns[3:]  # 从第4列开始是日期
        
        # 筛选日期范围
        target_dates = []
        for col in date_columns:
            if start_date <= str(col) <= end_date:
                target_dates.append(col)
        
        print(f"目标日期范围: {len(target_dates)} 天")
        
        # 按组别组织人员信息
        group_personnel = defaultdict(list)
        for _, row in self.schedule_df.iterrows():
            group_name = row.iloc[0]
            if '第' in str(group_name) and '组' in str(group_name) and int(str(group_name)[1:3].replace('组','')) <= 12:
                personnel = {
                    'name': row.iloc[1],
                    'employee_id': row.iloc[2],
                    'group': group_name,
                    'schedule': dict(zip(date_columns, row.iloc[3:3+len(date_columns)]))
                }
                group_personnel[group_name].append(personnel)
        
        # 制定分配计划
        assignment_plan = self._create_assignment_plan(group_personnel, target_dates)
        return assignment_plan
    
    def _create_assignment_plan(self, group_personnel, target_dates):
        """创建人员分配计划"""
        all_personnel = []
        for group, persons in group_personnel.items():
            all_personnel.extend(persons)
        
        assignment_records = []
        personnel_count = Counter()
        last_assigned = {person['employee_id']: None for person in all_personnel}
        
        # 为每个日期分配人员
        for date in target_dates:
            daily_assignment = []
            groups_used_today = Counter()
            
            # 随机打乱人员顺序以确保公平性
            random.shuffle(all_personnel)
            
            for person in all_personnel:
                if len(daily_assignment) >= 6:  # 每天最多6人
                    break
                    
                # 检查条件
                if (person['schedule'][date] == 'A' and  # A班
                    personnel_count[person['employee_id']] < 3 and  # 少于3次
                    groups_used_today[person['group']] < 2 and  # 每组最多2人
                    (last_assigned[person['employee_id']] is None or 
                     target_dates.index(date) - target_dates.index(last_assigned[person['employee_id']]) > 1)):  # 不连续
                    
                    daily_assignment.append(person)
                    groups_used_today[person['group']] += 1
                    last_assigned[person['employee_id']] = date
            
            # 如果人数不足，放宽条件（允许连续但保持其他条件）
            if len(daily_assignment) < 3:
                for person in all_personnel:
                    if len(daily_assignment) >= 6:
                        break
                    if (person['schedule'][date] == 'A' and
                        personnel_count[person['employee_id']] < 3 and
                        groups_used_today[person['group']] < 2 and
                        person['employee_id'] not in [p['employee_id'] for p in daily_assignment]):
                        
                        daily_assignment.append(person)
                        groups_used_today[person['group']] += 1
                        last_assigned[person['employee_id']] = date
            
            # 更新计数
            for person in daily_assignment:
                personnel_count[person['employee_id']] += 1
            
            assignment_records.append({
                'date': date,
                'personnel': daily_assignment.copy(),
                'personnel_count': len(daily_assignment)
            })
        
        # 最终调整，确保每人恰好3次
        self._balance_assignments(assignment_records, all_personnel, personnel_count, target_dates)
        
        return assignment_records
    
    def _balance_assignments(self, assignment_records, all_personnel, personnel_count, target_dates):
        """平衡分配次数，确保每人恰好3次"""
        # 找出分配不足的人员
        under_assigned = [p for p in all_personnel if personnel_count[p['employee_id']] < 3]
        over_assigned = [p for p in all_personnel if personnel_count[p['employee_id']] > 3]
        
        print(f"需要调整: {len(under_assigned)}人分配不足, {len(over_assigned)}人分配过多")
        
        # 为分配不足的人员寻找合适的时间
        for person in under_assigned:
            needed = 3 - personnel_count[person['employee_id']]
            for _ in range(needed):
                # 寻找可以安排的时间
                for date_idx, record in enumerate(assignment_records):
                    date = record['date']
                    if (person['schedule'][date] == 'A' and
                        len(record['personnel']) < 6 and
                        Counter([p['group'] for p in record['personnel']])[person['group']] < 2 and
                        person['employee_id'] not in [p['employee_id'] for p in record['personnel']]):
                        
                        # 检查是否连续（允许在必要时连续）
                        can_assign = True
                        if date_idx > 0:
                            prev_date = assignment_records[date_idx-1]['date']
                            prev_personnel_ids = [p['employee_id'] for p in assignment_records[date_idx-1]['personnel']]
                            if person['employee_id'] in prev_personnel_ids:
                                # 如果前一天也有分配，需要移除前一天的分配
                                assignment_records[date_idx-1]['personnel'] = [
                                    p for p in assignment_records[date_idx-1]['personnel'] 
                                    if p['employee_id'] != person['employee_id']
                                ]
                                personnel_count[person['employee_id']] -= 1
                        
                        if can_assign:
                            record['personnel'].append(person)
                            personnel_count[person['employee_id']] += 1
                            record['personnel_count'] = len(record['personnel'])
                            break
    
    def assign_brands(self, assignment_records):
        """分配品牌给每个盘点日"""
        # 按数量排序品牌
        sorted_brands = self.brand_df.sort_values('数量', ascending=False).to_dict('records')
        total_brands = len(sorted_brands)
        total_days = len(assignment_records)
        
        brands_per_day = total_brands // total_days
        remainder = total_brands % total_days
        
        print(f"品牌分配: {total_brands}个品牌, {total_days}天, 每天约{brands_per_day}个品牌")
        
        # 分配品牌
        brand_index = 0
        for i, record in enumerate(assignment_records):
            day_brand_count = brands_per_day + (1 if i < remainder else 0)
            assigned_brands = []
            
            # 按数量大小搭配分配
            for j in range(day_brand_count):
                if brand_index < len(sorted_brands):
                    assigned_brands.append(sorted_brands[brand_index])
                    brand_index += 1
            
            record['assigned_brands'] = assigned_brands
            record['brand_count'] = len(assigned_brands)
    
    def generate_final_schedule(self, assignment_records):
        """生成最终盘点计划表"""
        final_schedule = []
        personnel_stats = defaultdict(int)
        
        for record in assignment_records:
            personnel_names = [f"{p['name']}({p['group']})" for p in record['personnel']]
            brand_names = [f"{brand['品牌名称']}({brand['数量']})" for brand in record['assigned_brands']]
            
            final_schedule.append({
                '日期': record['date'],
                '盘点人员': '、'.join(personnel_names),
                '分配品牌': '、'.join(brand_names),
                '人员数量': len(record['personnel']),
                '品牌数量': len(record['assigned_brands'])
            })
            
            # 统计人员次数
            for person in record['personnel']:
                personnel_stats[person['name']] += 1
        
        return pd.DataFrame(final_schedule), personnel_stats
    
    def run_complete_assignment(self, schedule_file, brand_file):
        """运行完整的分配流程"""
        print("开始盘点分配系统...")
        
        # 1. 加载数据
        self.load_data(schedule_file, brand_file)
        
        # 2. 提取A班人员
        print("\n正在提取A班人员...")
        assignment_records = self.extract_a_shift_personnel()
        
        # 3. 分配品牌
        print("\n正在分配品牌...")
        self.assign_brands(assignment_records)
        
        # 4. 生成最终计划
        print("\n生成最终盘点计划...")
        final_schedule, personnel_stats = self.generate_final_schedule(assignment_records)
        
        # 5. 输出统计信息
        print("\n=== 分配统计 ===")
        print(f"盘点天数: {len(assignment_records)}")
        print(f"总品牌数: {len(self.brand_df)}")
        print(f"人员分配统计:")
        for name, count in sorted(personnel_stats.items()):
            print(f"  {name}: {count}次")
        
        return final_schedule, personnel_stats

# 使用示例
if __name__ == "__main__":
    # 创建分配系统实例
    system = InventoryAssignmentSystem()
    
    # 运行完整分配（需要替换为实际文件路径）
    try:
        final_schedule, stats = system.run_complete_assignment(
            schedule_file='班表.xlsx', 
            brand_file='盘点品牌.xlsx'
        )
        
        # 保存结果到Excel
        with pd.ExcelWriter('盘点分配结果.xlsx') as writer:
            final_schedule.to_excel(writer, sheet_name='每日盘点计划', index=False)
            
            # 添加人员统计表
            stats_df = pd.DataFrame([
                {'姓名': name, '分配次数': count} 
                for name, count in stats.items()
            ])
            stats_df.to_excel(writer, sheet_name='人员分配统计', index=False)
            
            # 添加品牌分配明细
            brand_assignments = []
            for record in system.assignment_plan:
                for brand in record['assigned_brands']:
                    brand_assignments.append({
                        '日期': record['date'],
                        '品牌名称': brand['品牌名称'],
                        '品牌代码': brand['品牌代码'],
                        '数量': brand['数量']
                    })
            brand_assignments_df = pd.DataFrame(brand_assignments)
            brand_assignments_df.to_excel(writer, sheet_name='品牌分配明细', index=False)
        
        print("\n✅ 分配完成！结果已保存到 '盘点分配结果.xlsx'")
        
        # 显示前几行结果
        print("\n前5天盘点计划:")
        print(final_schedule.head())
        
    except Exception as e:
        print(f"错误: {e}")
        print("请检查文件路径和数据格式")