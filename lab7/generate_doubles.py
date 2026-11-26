import argparse
import random

from pyflink.common import Encoder, Types, WatermarkStrategy
from pyflink.datastream import RuntimeExecutionMode, StreamExecutionEnvironment
from pyflink.datastream.connectors.file_system import FileSink, OutputFileConfig, RollingPolicy
from pyflink.datastream.connectors.number_seq import NumberSequenceSource

def generate(count, output_path, parallelism):
    env = StreamExecutionEnvironment.get_execution_environment()
    env.set_runtime_mode(RuntimeExecutionMode.BATCH)
    env.set_parallelism(parallelism)

    ds = env.from_source(
        source=NumberSequenceSource(1, count), # produkuj liczby od 1 do count, podziel na podzadania
        watermark_strategy=WatermarkStrategy.no_watermarks(), # wyłącz znaczniki czasu
        source_name="number_sequence",
        type_info=Types.LONG(), # typ elemntów w strumieniu danych (long)
    )

    ds = ds.map(lambda _: random.random(), output_type=Types.DOUBLE()) # ignoruj wartość ze źródła (to jest tylko counter), zwróć losowego doubla



    # pliki ustawiają nazwy w stylu doubles-{...}.txt
    ds.sink_to(
        FileSink.for_row_format(output_path, Encoder.simple_string_encoder()) # zapisz każdy element jako jedną linię tekstu
        .with_output_file_config(
            OutputFileConfig.builder()
            .with_part_prefix("doubles")
            .with_part_suffix(".txt")
            .build()
        )
        .with_rolling_policy(RollingPolicy.default_rolling_policy()) # duże pliki rozbijamy na mniejsze (128 MB), albo nie zapsiywany przez 60s
        .build()
    )

    env.execute("generate-doubles") # uruchom joba

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--count", type=int, default=10_000_000)
    parser.add_argument("--output", required=True)
    parser.add_argument("--parallelism", type=int, default=4)
    args = parser.parse_args()
    generate(args.count, args.output, args.parallelism)