import re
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

    chunks = re.split("^>",data, flags=re.MULTILINE)[1:]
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
        #Check if the header contains 'chromosome' or 'plasmid'
        if "chromosome:" in remaining_parts:
            chrom_parts = remaining_parts.split("chromosome:")[1].split(":")
        elif "plasmid:" in remaining_parts:
            chrom_parts = remaining_parts.split("plasmid:")[1].split(":")
        
        entry["chromosome"] = chrom_parts[0]
        entry["start"] = chrom_parts[2]
        entry["end"] = chrom_parts[3]
        if (len (chrom_parts) > 4):
            entry["strand"] = chrom_parts[4].split(" ")[0]
            
        if "description:" in remaining_parts:
            desc_index = remaining_parts.find("description:")
            entry["description"] = remaining_parts[
                desc_index + len("description:") :
            ].strip()
        for part in remaining_parts:
            if ":" in part and "chromosome:" not in part and "plasmid:" not in part and "description:" not in part:
                key, value = part.split(":", 1)  # Split into key and value
                entry[key] = value
                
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
        with open(ToParse, "r") as file:
            data = file.read()
    else:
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
    }
