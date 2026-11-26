"""命令行入口。"""
import argparse
import logging
from pathlib import Path

from dotenv import load_dotenv

from .simulated_data_generator import generate_demo_database

ROOT = Path(__file__).resolve().parents[1]


def load_environment(env_path: Path | None = None) -> bool:
    """从项目.env加载配置，且不覆盖系统或测试已注入的环境变量。"""
    return load_dotenv(dotenv_path=env_path or ROOT / ".env", override=False)


def main() -> None:
    """重建数据库或启动 Gradio 页面。"""
    # 必须先加载.env，再导入会读取供应商环境变量的Web模块。
    load_environment()
    logging.basicConfig(level=logging.WARNING, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    # 仅打开解析链路的结构化开发日志，不记录密钥、请求头或完整系统Prompt。
    logging.getLogger("src.llm_client").setLevel(logging.INFO)
    logging.getLogger("src.request_parser").setLevel(logging.INFO)
    parser = argparse.ArgumentParser()
    parser.add_argument("--reset-db", action="store_true", help="重新生成演示数据库")
    parser.add_argument("--server-name", default="127.0.0.1")
    parser.add_argument("--server-port", type=int, default=7860)
    args = parser.parse_args()
    db_path = ROOT / "data" / "experiment_demo.db"
    if args.reset_db or not db_path.exists():
        generate_demo_database(db_path)
        print(f"演示数据库已生成：{db_path}")
    if not args.reset_db:
        from .web_app import build_app
        build_app().launch(server_name=args.server_name, server_port=args.server_port)


if __name__ == "__main__":
    main()
