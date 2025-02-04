document.addEventListener("DOMContentLoaded", function () {

    // Récupérer les éléments du DOM
    const selectChrom = document.getElementById('select_myK');
    const zoomSlider = document.getElementById("zoom-range");
    const windowSlider = document.getElementById("window-range");

    const windowInput = document.getElementById("window-input");

    const tooltip = d3.select("#tooltip");
    // Afficher le tooltip
    tooltip.style("display", "block").style("opacity", 0.9);

    // Définir les variables (valeur qui vont changer donc on les met en let)
    let zoomLevel = 1;
    let windowStart = 1;
    let maxChromosomeSize = null;
    let visibleRange = null;
    let xScale = d3.scaleLinear();

    let chromsequence = "";
    let selectedGeneData = [];
    let currentChromosome = "";

    // on recupere les attributs de la balise svg
    const svg = d3.select("svg");
    const width = +svg.attr("width");
    const height = +svg.attr("height");

    // Paramètres pour l'affichage des bases
    const lineLength = 105; // Nombre de bases par ligne
    const baseHeight = 20; // Hauteur de chaque ligne de bases
    const spaceBetweenLines = 5; // Espacement entre les lignes

    function getStrandLabel(strand) {
        // Fonction pour le sens du gène car on a perdu les données de la base de données 
        // on en fait que manipuler des chiffres 
        switch (strand) {
            case 1:
                return "Forward";
            case -1:
                return "Reverse";
            case 0:
                return "Unknown";
            default:
                return "Unknown"; // Cas par défaut, au cas où il y aurait des valeurs imprévues
        }
    }


    windowInput.addEventListener("change", function () {
        // METTRE A JOUR LA POSITION DE LA FENETRE (direct input)

        let newStart = parseInt(windowInput.value, 10);
        
        // Vérifier que la valeur est valide
        if (isNaN(newStart) || newStart < 0 || newStart > maxChromosomeSize - visibleRange) {
            alert("Position invalide ! ");
            return;
        }
    
        windowStart = newStart;
        windowSlider.value = newStart; // Met à jour le slider aussi
        xScale.domain([windowStart, windowStart + visibleRange]);
    
        fetchSequence();
        updateXAxis();
    });
    


    selectChrom.addEventListener('change', function() {
        // METTRE A JOUR LE CHROMOSOME

        currentChromosome = this.value;
        if (!currentChromosome) return;
        fetch(`/api/chromosome/${currentChromosome}/segment/?start=0&end=${Math.floor(windowStart+visibleRange)}`)
            .then(response => response.json())
            .then(data => {
                chromsequence = data.sequence;  
                maxChromosomeSize = data.totalLength;
                visibleRange = maxChromosomeSize;
                windowSlider.max = maxChromosomeSize - visibleRange;
                
                xScale = d3.scaleLinear()
                .domain([windowStart, windowStart + visibleRange])
                .range([0, width]);
                fetchGenesForChromosome(currentChromosome);
                updateXAxis();

            })
            .catch(error => console.error("Error loading sequence:", error));
    });
 
    zoomSlider.addEventListener("input", function () {
        // METTRE A JOUR LE ZOOM

        windowInput.value = windowStart; // Synchronise l'input avec le slider
        zoomLevel = +zoomSlider.value;
        visibleRange = maxChromosomeSize / zoomLevel;

        if (windowStart + visibleRange > maxChromosomeSize) {
            windowStart = Math.max(0, maxChromosomeSize - visibleRange);
        }
        windowSlider.max = maxChromosomeSize - visibleRange;
        windowSlider.value = windowStart;
        windowInput.value = windowStart;
        document.getElementById("zoom-value").textContent = `Zoom: ${zoomLevel}x`;
        xScale.domain([windowStart, windowStart + visibleRange]);
        fetchSequence();
        updateXAxis();
    });

    windowSlider.addEventListener("input", function () {
        // METTRE A JOUR LA POSITION DE LA FENETRE (slider)

        windowStart = +windowSlider.value;
        xScale.domain([windowStart, windowStart + visibleRange]);
        windowInput.value = windowStart;
        fetchSequence();
        updateXAxis();

    });


    function fetchGenesForChromosome(chromosomeId) {
        // on récupère les infos des genes 
        fetch(`/api/chromosome/${chromosomeId}/`)
            .then(response => response.json())
            .then(data => {
                selectedGeneData = data;
                drawGenes();
            })
            .catch(error => console.error("Error loading genes:", error));
    }

    function fetchSequence() {
        // on recupère la sequence que l'on va afficher
        if (!currentChromosome) return;

        fetch(`/api/chromosome/${currentChromosome}/segment/?start=${Math.floor(windowStart)}&end=${Math.floor(windowStart+visibleRange)}`)
            .then(response => response.json())
            .then(data => {
                chromsequence = data.sequence;
                drawGenes();
            })
            .catch(error => console.error("Error loading sequence:", error));
    }

    function drawGenes() {
        // dessine les gène et les nucléotides
        svg.selectAll(".base").remove();
        svg.selectAll(".gene").remove();
        svg.selectAll(".gene")
            .data(selectedGeneData.filter(d =>  windowStart <= d.end && d.start <= windowStart + visibleRange))
            .enter()
            .append("rect")
            .attr("class", "gene")
            .attr("x", d => xScale(d.start))
            .attr("y", 50)
            .attr("width", d => Math.max(0, xScale(d.end - windowStart) - xScale(d.start - windowStart)))
            .attr("height", 50)
            .on("mouseover", (event, d) => {
                tooltip.style("display", "block")
                    .html(`<strong>${d.id}</strong><br>Start: ${d.start}<br>End: ${d.end}<br>Strand: ${getStrandLabel(d.strand)}`)
                    .style("left", (event.pageX + 10) + "px")
                    .style("top", (event.pageY + 10) + "px");

                if (chromsequence && chromsequence.length > 0) {

                    // met les nucleotides correspondant en oranges
                    svg.selectAll(".base")
                        .each(function(lineText, lineIndex) {
                            // Pour chaque ligne de bases, on itère sur les bases individuelles
                            d3.select(this)
                                .selectAll("tspan")
                                .each(function(base, baseIndex) {
                                    // Position de la base (calculée pour chaque base dans la ligne)
                                    let basePosition = windowStart + lineIndex * lineLength + baseIndex;

                                    // Si la base est dans la plage du gène, on la colore en orange
                                    if (d.start <= basePosition && basePosition <= d.end) {
                                        d3.select(this).attr("fill", "orange");
                                    }
                                });
                        });
                    }
            })         
            .on("mousemove", event => {
                tooltip.style.left = (event.pageX + 10) + "px";
                tooltip.style.top = (event.pageY + 10) + "px";
            })
            .on("mouseout", (event,d) => {
                tooltip.style("display", "none");
                
                if (chromsequence && chromsequence.length > 0) {

                    svg.selectAll(".base")
                    .each(function(lineText, lineIndex) {
                        d3.select(this)
                            .selectAll("tspan")
                            .each(function(base, baseIndex) {
                                let basePosition = windowStart + lineIndex * lineLength + baseIndex;
        
                                // Vérifie si la base est dans un gène
                                const isBaseInGene = selectedGeneData.some(g => g.start <= basePosition && basePosition <= g.end);
                                
                                // Si la base est dans un gène, la mettre en bleu, sinon noir
                                d3.select(this).attr("fill", isBaseInGene ? "blue" : "black");
                            });
                    });
                }
            })
            .on("click", (event,d) => {
                const url = `/gene/${d.id}`;
                window.open(url);
            });
        
       
        // Si chromsequence est bien initialisé
        if (chromsequence && chromsequence.length > 0) {


            const lines = [];
            // Diviser la séquence en lignes de "lineLength" bases
            for (let i = 0; i < chromsequence.length; i += lineLength) {
                lines.push(chromsequence.substring(i, i + lineLength));
            }
            // Dessiner chaque ligne de bases
            svg.selectAll(".base")
                .data(lines)
                .enter()
                .append("text")
                .attr("class", "base")
                .attr("x", 10)  
                .attr("y", (d, lineIndex) => (lineIndex * (baseHeight + spaceBetweenLines)) + 150)  
                .attr("font-size", "16px")
                .each(function (lineText, lineIndex) {
                    d3.select(this)
                        .selectAll("tspan")
                        .data(lineText.split("")) // Split into single characters
                        .enter()
                        .append("tspan")
                        .attr("x", (base, baseIndex) => 10 + baseIndex * 10)
                        .attr("y", (lineIndex * (baseHeight + spaceBetweenLines)) + 150)
                        .text(base => base)
                        .attr("fill", (base, baseIndex) => {
                            let basePosition = windowStart + lineIndex * lineLength + baseIndex ;
                            const isBaseInGene = selectedGeneData.some(g => g.start <= basePosition && basePosition <= g.end);
                            return isBaseInGene ? "blue" : "black";
                        });
                });
        }
        
    }

    // Dessiner l'echelle
    function updateXAxis() {
        svg.select(".x-axis").remove(); // Supprimer l'axe précédent
        const xAxis = d3.axisBottom(xScale).ticks(10);
        svg.append("g")
            .attr("class", "x-axis")
            .attr("transform", `translate(0, 100)`)
            .call(xAxis);
    }

    // Initialisation de la page
    document.getElementById("zoom-value").textContent = `Zoom: ${zoomLevel}x`;
    document.getElementById("window-range").max = maxChromosomeSize - visibleRange;
    document.getElementById("window-range").value = windowStart;
    document.getElementById("window-input").value = windowStart;
    document.getElementById("zoom-range").value = zoomLevel;
});
