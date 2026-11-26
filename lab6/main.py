import os
import random
import secrets
import string
import time

from pyspark.sql import SparkSession, functions as F

HOLD_SECONDS = int(os.getenv("HOLD_SECONDS", 0))

STRING_MIN_LEN = int(os.getenv("STRING_MIN_LEN", 5))
STRING_MAX_LEN = int(os.getenv("STRING_MAX_LEN", 20))
STRINGS_PATH = "/data/strings"

def get_session(app_name: str) -> SparkSession:
    spark_master_url = os.getenv("SPARK_MASTER_URL", "spark://spark-master:7077")
    return (
        SparkSession.builder
        .appName(app_name)
        .master(spark_master_url)
        .getOrCreate()
    )


def example() -> None:
    spark = get_session("Example app")

    df = spark.createDataFrame(
        data=[
            (1, "Alice"),
            (2, "Bob"),
            (3, "Charlie"),
        ],
        schema=["id", "name"],
    )

    df.show()

    print(f"Total rows: {df.count()}")

    spark.stop()


def generate_numbers() -> None:
    spark = get_session("Number generator app")
    sc = spark.sparkContext # pobranie kontekstu SparkContext

    num_partitions = 10
    per_partition = 10_000_000 // num_partitions

    base_seed = secrets.randbits(32) # losowy seed bazowy
    print(f"Base seed: {base_seed}")

    def generate(idx, _items):
        # seed zależy od indeksu partycji -> każda partycja ma inny strumień
        rng = random.Random(base_seed + idx)
        for _ in range(per_partition):
            yield rng.random()

    def summarize(idx, values):
        n, total, first = 0, 0.0, None
        for v in values:
            if first is None:
                first = v
            n += 1
            total += v
        yield idx, n, total, first
    
    # 10 liczb rozproszone na 10 partycji (1 element na partycję)
    numbers = (
        sc.parallelize(range(num_partitions), num_partitions)
        .mapPartitionsWithIndex(generate)
    )
    
    sc.setJobDescription("6.2 generowanie 10 mln losowych doubli")
    
    stats = numbers.mapPartitionsWithIndex(summarize).collect()

    for idx, n, total, first in sorted(stats):
        print(f"Partition {idx}: count={n}, sum={total}, first={first}, mean={total / n if n > 0 else 0}")

    n_all = sum(s[1] for s in stats)
    print(f"Total count: {n_all}, expected: {num_partitions * per_partition}")
    print(f"Distinct first values: {len({s[2] for s in stats})} / {len(stats)}")

    spark.stop()


def create_random_strings() -> None:
    spark = get_session("Create random strings app")
    sc = spark.sparkContext

    num_partitions = 10
    per_partition = 1_000_000 // num_partitions

    base_seed = secrets.randbits(32)
    lo, hi = STRING_MIN_LEN, STRING_MAX_LEN
    alphabet = string.ascii_letters + string.digits

    print(f"Base seed: {base_seed}, length in [{lo}, {hi}]")

    def generate(idx, _items):
        rng = random.Random(base_seed + idx)
        for _ in range(per_partition):
            length = rng.randint(lo, hi)  # włącznie z obu końców
            yield "".join(rng.choices(alphabet, k=length))

    strings = (
        sc.parallelize(range(num_partitions), num_partitions)
        .mapPartitionsWithIndex(generate)
    )

    df = spark.createDataFrame(strings.map(lambda s: (s,)), schema="value string")
    sc.setJobDescription("6.3 zapis: 1 000 000 losowych stringów -> /data/strings")
    df.write.mode("overwrite").text(STRINGS_PATH)  # jeden string = jedna linia
    print(f"Saved to {STRINGS_PATH}")

    hold_ui(spark)
    spark.stop()


def count_characters() -> None:
    spark = get_session("Count characters app")

    df = spark.read.text(STRINGS_PATH)  # kolumna "value"
    spark.sparkContext.setJobDescription("6.3 odczyt: liczenie znaków w zapisanych stringach")

    row = df.agg(
        F.count("*").alias("rows"),
        F.sum(F.length("value")).alias("chars"),
        F.min(F.length("value")).alias("min_len"),
        F.max(F.length("value")).alias("max_len"),
    ).first()    

    print(f"Rows: {row['rows']}")
    print(f"Total characters: {row['chars']}")
    print(f"Length min/max: {row['min_len']}/{row['max_len']}, "
          f"avg: {row['chars'] / row['rows']:.2f}")

    hold_ui(spark)
    spark.stop()


def hold_ui(spark: SparkSession) -> None:
    # trzyma aplikację przy życiu, żeby Spark UI (port 4040) było dostępne
    if HOLD_SECONDS > 0:
        print(f"Spark UI: http://localhost:4040 (holding for {HOLD_SECONDS} seconds)", flush=True)
        time.sleep(HOLD_SECONDS)

def main():
    # example()

    generate_numbers()

    create_random_strings()

    count_characters()


if __name__ == "__main__":
    main()

