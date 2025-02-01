import re


def search_method(input):
    if input.startswith("%") and input.endswith("%"):
        return "motif"
    elif input.startswith("%"):
        return "end"
    elif input.endswith("%"):
        return "start"
    elif "%" not in input:
        return "exact"

def parse(ToParse, isFile):
    """
    Parse the CDS or pep data
    Take one or a chunk of CDS data and return a dictionary with the parsed data
    @input :
            ToParse : string : the text to parse
            isFiles : boolean : True if the input is a file, False if it is a string
    @return : entries: list : list of dictionaries with the parsed data
    """
    entries = []
    if isFile:
        with open(ToParse, "r") as file:
            data = file.read()
    else:
        data = ToParse

    chunks = re.split("^>", data, flags=re.MULTILINE)[1:]
    # Splitting the data into chunks
    for chunk in chunks:
        lines = chunk.strip().split("\n")
        header = lines[0]
        sequence = "".join(lines[1:])

        # Spliting header into parts
        parts = header.split(" ")
        entry = {"id": parts[0], "type": parts[1]}
        # Parsing the rest
        remaining_parts = " ".join(parts[2:])
        # Check if the header contains 'chromosome' or 'plasmid'
        if "chromosome:" in remaining_parts:
            chrom_parts = remaining_parts.split("chromosome:")[1].split(":")
        elif "plasmid:" in remaining_parts:
            # on ignore les plasmides pour se simplifier la tache
            break
            # chrom_parts = remaining_parts.split("plasmid:")[1].split(":")
        entry["chromosome"] = chrom_parts[0]
        entry["start"] = chrom_parts[2]
        entry["end"] = chrom_parts[3]
        if len(chrom_parts) > 4:
            entry["strand"] = chrom_parts[4].split(" ")[0]
        else:
            entry["strand"] = 0

        if "description:" in remaining_parts:
            desc_index = remaining_parts.find("description:")
            entry["description"] = remaining_parts[
                desc_index + len("description:") :
            ].strip()
        annot_keys = [
            "gene",
            "gene_biotype",
            "transcript_biotype",
            "gene_symbol",
            "description",
        ]
        for key in annot_keys:
            if key in remaining_parts:
                key_index = remaining_parts.find(key)
                key_value = remaining_parts[key_index + len(key) + 1 :]
                if key != "description":
                    if " " in key_value:
                        key_value = key_value.split(" ")[0]
                entry[key] = key_value

        entry["sequence"] = sequence
        entries.append(entry)
    return entries


def parse_allgenome(ToParse, isFile):
    """
    Parse the genome data.
    Take the genome data or a file containing the genome data and return the parsed data.
    @input :
        ToParse : string : the text to parse
        isFiles : boolean : True if the input is a file, False if it is a string
    @return : dict : the parsed genome data
    """
    if isFile:
        # Species, strain and subtrain
        name = ToParse.split("/")[-1].replace(".fa", "")
        match = re.search(
            r"^(?P<species>[A-Za-z]+_[a-z]+)(_(?P<strain>str_[a-z0-9_]+))?(?:_substr_(?P<substrain>[a-z0-9]+))?",
            name,
        )
        species = str(match.group("species")).replace("_", " ")
        strain = str(match.group("strain")).replace("str_", "")
        substrain = str(match.group("substrain")).replace("substr_", "")
        with open(ToParse, "r") as file:
            data = file.read()
    else:
        species = ("Unknown",)
        strain = ("Unknown",)
        substrain = ("Unknown",)
        data = ToParse

    # Split header and sequence
    lines = data.split("\n")
    header = lines[0].lstrip(">")
    sequence = "".join(lines[1:])
    # Parse header
    parts = header.split(" ")
    chromosome_parts = [part for part in parts if "chromosome:" in part][0].split(":")
    return {
        "chromosome": chromosome_parts[1],
        "start": int(chromosome_parts[3]),
        "end": int(chromosome_parts[4]),
        "strand": int(chromosome_parts[5]),
        "sequence": sequence.replace("\n", ""),
        "species": species,
        "strain": strain,
        "substrain": substrain,
    }
