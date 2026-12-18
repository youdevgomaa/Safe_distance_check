set -euo pipefail
cd "$(dirname "$0")"
mkdir -p raw
count=0
while read -r url name; do
    [[ -z "${url:-}" || "$url" == \#* ]] && continue
    echo "downloading $name"
    curl -fsSL "$url" -o "raw/$name"
    count=$((count + 1))
done < sources.txt
echo "done: $count photo(s) in data/raw/"
