## 特性名称: 01 功能测试
-----
## 特性名称: 表单扩展层
-----
## 特性名称: EXL04-运行即席
-----
## 特性名称: EXL0402-数据追溯
-----
## 特性名称: EXL040203-合并数据追溯
-----
## 特性名称: 后端
-----
### 用例名称： 【即席】新增行数据追溯币种转换-入参Currency非DefaultCurrency，追溯的数据不改变Currency值
- 用例名称: 【即席】新增行数据追溯币种转换-入参Currency非DefaultCurrency，追溯的数据不改变Currency值
- 用例编号: EXL040203_096
- 测试阶段: Beta
- 自动化类型: false
- 可自动化用例: false
- 用例等级: level 2
- 前置条件: 1.用户正常登录EFM系统；
2.用户拥有即席管理权限，拥有数据权限；
- 测试步骤: 1、调接口efm/adHocAnalysisService/services/adhocrun/dataTraceFacade/v1/adhoc/cell/trace
2、 "displayType"传"INSERT_ROW",Currency传非DefaultCurrency
- 预期结果: 1、返回的来源数据Currency不需要做处理
- 脚本路径:
- 最新结果: Passed
-----
### 用例名称： 【即席】新增sheet页数据追溯币种转换-入参Currency非DefaultCurrency，追溯的数据不改变Currency值
- 用例名称: 【即席】新增sheet页数据追溯币种转换-入参Currency非DefaultCurrency，追溯的数据不改变Currency值
- 用例编号: EXL040203_097
- 测试阶段: Beta
- 自动化类型: false
- 可自动化用例: false
- 用例等级: level 2
- 前置条件: 1.用户正常登录EFM系统；
2.用户拥有即席管理权限，拥有数据权限；
- 测试步骤: 1、调接口efm/adHocAnalysisService/services/adhocrun/dataTraceFacade/v1/adhoc/cell/trace
2、 "displayType"传"NEW_SHEET",Currency传非DefaultCurrency
- 预期结果: 1、返回的来源数据Currency不需要做处理
- 脚本路径:
- 最新结果: Passed
