from pathlib import Path
import sys

from dotenv import dotenv_values


REQUIRED_KEYS = [
    "PROJECT_NAME",
    "APP_ENV",
    "APP_HOST",
    "APP_PORT",
    "PUBLIC_BASE_URL",
    "DATABASE_URL",
    "SERPAPI_API_KEY",
]


def main() -> int:
    env_path = Path(__file__).resolve().parents[1] / ".env"
    if not env_path.exists():
        print(f"Missing env file: {env_path}")
        return 1

    values = dotenv_values(env_path)
    missing = [key for key in REQUIRED_KEYS if not values.get(key)]
    if missing:
        print("Missing required environment values:")
        for key in missing:
            print(f"  - {key}")
        return 1

    print("Environment validation passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

