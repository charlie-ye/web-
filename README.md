启动powershell，进入E：VS Code\web查找
输入.\venv\Scripts\activate以启动虚拟环境
输入python main.py --web启动后端文件，弹出网页，终端上显示域名和端口号
在网页上添加想要查找的网站RSS，再次打开终端启动虚拟环境，在启动后端之前
执行采集
python main.py --collect   Python main.py——collect
执行处理
python main.py --process   Python main.py——process
终端有显示
如要删除情报原，则在打开后端之前输入python delete_sources.py
或python delete_specific_sources.py

如果有VS Code 直接在终端操作即可
第一次上传，感觉有点麻烦，用的vscode的  AI插件辅助完成
