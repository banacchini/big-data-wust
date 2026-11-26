import argparse

from pyflink.common import Encoder, Types, WatermarkStrategy
from pyflink.datastream import RuntimeExecutionMode, StreamExecutionEnvironment
from pyflink.datastream.connectors.file_system import (
    FileSink,
    FileSource,
    OutputFileConfig,
    RollingPolicy,
    StreamFormat,
)

def count_chars(input_path, output_path, parallelism):
    env = StreamExecutionEnvironment.get_execution_environment()
    env.set_runtime_mode(RuntimeExecutionMode.BATCH)
    env.set_parallelism(parallelism)

    ds = env.from_source(
        source=FileSource.for_record_stream_format( # czyta pliki tekstowe linia po lonii
            StreamFormat.text_line_format(), input_path
        )
        .process_static_file_set() # czytamy to co jest i kończymy (zbiór plików skończony)
        .build(),
        watermark_strategy=WatermarkStrategy.no_watermarks(),
        source_name="file_source",
    )

    total = (
        ds.map(lambda line: len(line), output_type=Types.LONG())
        .key_by(lambda _: 0) # każdy rekord ma ten sam klucz żeby reduce je zsumował w jednym miejscu
        # alternatywa -> rozdzielić to na podzadania i zsumować w jednym miejscu, ale to wymagałoby dodatkowego operatora (np. sum)
        .reduce(lambda a, b: a + b) # dodaj długości
    )

    total.sink_to(
        FileSink.for_row_format(output_path, Encoder.simple_string_encoder())
        .with_output_file_config(
            OutputFileConfig.builder()
            .with_part_prefix("char_count")
            .with_part_suffix(".txt")
            .build()
        )
        .with_rolling_policy(RollingPolicy.default_rolling_policy())
        .build()
    )

    env.execute("count-chars")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--parallelism", type=int, default=4)
    args = parser.parse_args()
    count_chars(args.input, args.output, args.parallelism)