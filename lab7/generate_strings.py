import argparse
import random
import string

from pyflink.common import Encoder, Types, WatermarkStrategy
from pyflink.datastream import RuntimeExecutionMode, StreamExecutionEnvironment
from pyflink.datastream.connectors.file_system import FileSink, OutputFileConfig, RollingPolicy
from pyflink.datastream.connectors.number_seq import NumberSequenceSource

ALPHABET = string.ascii_letters + string.digits


def generate(count, min_length, max_length, output_path, parallelism):
    env = StreamExecutionEnvironment.get_execution_environment()
    env.set_runtime_mode(RuntimeExecutionMode.BATCH)
    env.set_parallelism(parallelism)

    ds = env.from_source(
        source=NumberSequenceSource(1, count),
        watermark_strategy=WatermarkStrategy.no_watermarks(),
        source_name="number_sequence",
        type_info=Types.LONG(),
    )

    ds = ds.map(
        lambda _: "".join( # joinuj stringi w jeden string
            random.choices(ALPHABET, k=random.randint(min_length, max_length)) #losuj dlugosc i choice z alfabetu
        ),
        output_type=Types.STRING(),
    )

    ds.sink_to(
        FileSink.for_row_format(output_path, Encoder.simple_string_encoder())
        .with_output_file_config(
            OutputFileConfig.builder()
            .with_part_prefix("strings")
            .with_part_suffix(".txt")
            .build()
        )
        .with_rolling_policy(RollingPolicy.default_rolling_policy())
        .build()
    )

    env.execute("generate-strings")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--count", type=int, default=1_000_000)
    parser.add_argument("--min-length", type=int, default=5)
    parser.add_argument("--max-length", type=int, default=50)
    parser.add_argument("--output", required=True)
    parser.add_argument("--parallelism", type=int, default=4)
    args = parser.parse_args()
    if args.min_length > args.max_length:
        parser.error("--min-length nie może być większe niż --max-length")
    generate(args.count, args.min_length, args.max_length, args.output, args.parallelism)