import argparse
import re

from pyflink.common import Encoder, Types, WatermarkStrategy
from pyflink.datastream import RuntimeExecutionMode, StreamExecutionEnvironment
from pyflink.datastream.connectors.file_system import (
    FileSink,
    FileSource,
    OutputFileConfig,
    RollingPolicy,
    StreamFormat,
)

WORD = re.compile(r"[^\W\d_]+") # ciąg liter bez cyfr i interpunkcji


def tokenize(line):
    yield from WORD.findall(line.lower()) # zwraca słowa z linii jako generator - apostrof dzieli słowo -> don't jest rozbijane na don i t

def word_count(input_path, output_path, parallelism):
    env = StreamExecutionEnvironment.get_execution_environment()
    env.set_runtime_mode(RuntimeExecutionMode.BATCH)
    env.set_parallelism(parallelism)

    ds = env.from_source(
        source=FileSource.for_record_stream_format(
            StreamFormat.text_line_format(), input_path
        )
        .process_static_file_set()
        .build(),
        watermark_strategy=WatermarkStrategy.no_watermarks(),
        source_name="file_source",
    )

    counts = (
        ds.flat_map(tokenize, output_type=Types.STRING()) # rozbij linie na słowa i zwróć jako stringi
        .map(lambda w: (w, 1), output_type=Types.TUPLE([Types.STRING(), Types.INT()])) # rozbij słowo na parę (słowo, 1) żeby można było zliczać
        .key_by(lambda t: t[0]) # grupuj po słowie
        .reduce(lambda a, b: (a[0], a[1] + b[1])) # zsumuj liczby dla każdego słowa
        .map(lambda t: f"{t[0]}\t{t[1]}", output_type=Types.STRING()) # zamień krotkę (słowo, liczba) na string słowo<TAB>liczba
    )

    counts.sink_to(
        FileSink.for_row_format(output_path, Encoder.simple_string_encoder())
        .with_output_file_config(
            OutputFileConfig.builder()
            .with_part_prefix("wordcount")
            .with_part_suffix(".txt")
            .build()
        )
        .with_rolling_policy(RollingPolicy.default_rolling_policy())
        .build()
    )

    env.execute("word-count")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--parallelism", type=int, default=4)
    args = parser.parse_args()
    word_count(args.input, args.output, args.parallelism)