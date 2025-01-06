def parse(ToParse, isFile):
    """
    Parse the CDS or pep data
    Take one or a chunk of CDS data and return a dictionary with the parsed data
    @input : 
            ToParse : string : the text to parse
            isFiles : boolean : True if the input is a file, False if it is a string
    @return : cds_entriees: list : list of dictionaries with the parsed data
    """
    entries = []
    if isFile:
        with open(ToParse, "r") as file:
            data = file.read()
    else:
        data = ToParse

    chunks = data.split(">")[1:]  # ignoring first empty chunks
    for chunk in chunks:
        lines = chunk.strip().split("\n")
        header = lines[0]
        sequence = "".join(lines[1:])
        info = header.split(" ")

        entry = {
            "id": info[0],
            "type": info[1],
            "chromosome": info[2],
            "start": info[3],
            "end": info[4],
            "strand": info[5],
            "gene_id": info[6],
            "gene_biotype": info[7],
            "transcript_biotype": info[8],
            "gene_symbol": info[9],
            "description": "".join(info[10:]),
            "sequence": sequence,
        }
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
    lines = data.split('\n')
    header = lines[0].lstrip('>')
    sequence = ''.join(lines[1:])

    # Parse header
    info = header.split(' ')
    info = [part for part in info if "chromosome:" in part][0].split(':')

    return {
        'id': info[0],
        'chromosome': info[1],
        'start': int(info[4]),
        'end': int(info[5]),
        'strand': int(info[6]),
        'sequence': sequence.replace('\n','')

    }
