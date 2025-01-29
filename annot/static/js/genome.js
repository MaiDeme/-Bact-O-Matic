document.addEventListener("DOMContentLoaded", function () {
    const selectChrom = document.getElementById('select_myK');
    const zoomSlider = document.getElementById("zoom-range");
    const windowSlider = document.getElementById("window-range");

    const windowInput = document.getElementById("window-input");

    const tooltip = d3.select("#tooltip");
    tooltip.style("display", "block").style("opacity", 0.9);

   
    let zoomLevel = 1;
    let windowStart = 0;
    let maxChromosomeSize = null;
    let visibleRange = null;
    let xScale = d3.scaleLinear();

    let chromsequence = "";
    let selectedGeneData = [];
    let currentChromosome = "";

    const svg = d3.select("svg");
    const width = +svg.attr("width");
    const height = +svg.attr("height");


    windowInput.addEventListener("change", function () {
        let newStart = parseInt(windowInput.value, 10);
        
        // Vérifier que la valeur est valide
        if (isNaN(newStart) || newStart < 0 || newStart > maxChromosomeSize - visibleRange) {
            alert("Position invalide !");
            return;
        }
    
        windowStart = newStart;
        windowSlider.value = newStart; // Met à jour le slider aussi
        xScale.domain([windowStart, windowStart + visibleRange]);
    
        fetchSequence();
        updateXAxis();
    });
    
    



    selectChrom.addEventListener('change', function() {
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

    function fetchGenesForChromosome(chromosomeId) {
        fetch(`/api/chromosome/${chromosomeId}/`)
            .then(response => response.json())
            .then(data => {
                selectedGeneData = data;
                drawGenes();
            })
            .catch(error => console.error("Error loading genes:", error));
    }

    function fetchSequence() {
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
        svg.selectAll(".base").remove();
        svg.selectAll(".gene").remove();

        svg.selectAll(".gene")
            .data(selectedGeneData.filter(d => d.end >= windowStart && d.start <= windowStart + visibleRange))
            .enter()
            .append("rect")
            .attr("class", "gene")
            .attr("x", d => xScale(d.start))
            .attr("y", 50)
            .attr("width", d => Math.max(0, xScale(d.end - windowStart) - xScale(d.start - windowStart)))
            .attr("height", 50)
            .on("mouseover", (event, d) => {
                tooltip.style("display", "block")
                    .html(`<strong>${d.id}</strong><br>Start: ${d.start}<br>End: ${d.end}`)
                    .style("left", (event.pageX + 10) + "px")
                    .style("top", (event.pageY + 10) + "px");

                // met les nucleotides correspondant en oranges
                svg.selectAll(".base")
                .filter((d,i) => {
                    const basePosition = windowStart + i;
                    console.log(basePosition);
                    console.log(selectedGeneData.some(gene => gene.start <= basePosition && gene.end >= basePosition))
                    return gene.start <= basePosition && gene.end >= basePosition;
                    })
                    .attr("fill", "orange");
            })
            .on("mousemove", event => {
                tooltip.style.left = (event.pageX + 10) + "px";
                tooltip.style.top = (event.pageY + 10) + "px";
            })
            .on("mouseout", () => {
                d3.select(this).classed("hovered", false);
                                svg.selectAll(".base")
                .filter((d, i) => {
                    const basePosition = windowStart + i;
                    return basePosition >= gene.start && basePosition <= gene.end;
                })
                .attr("fill", (d, i) => {
                    const basePosition = windowStart + i;
                    return selectedGeneData.some(g => 
                        basePosition >= g.start && basePosition <= g.end
                    ) ? "blue" : "black"; // ✅ Vérifie si ça fait partie d'un gène
                });
            })
            .on("click", (event,d) => {
                const url = `/gene_protein/${d.id}`;
                window.open(url);
            });
        
       
        // Si chromsequence est bien initialisé
        if (chromsequence && chromsequence.length > 0) {

            const lineLength = 105; // Nombre de bases par ligne
            const baseHeight = 20; // Hauteur de chaque ligne de bases
            const spaceBetweenLines = 5; // Espacement entre les lignes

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
                .attr("x", 10)  // Décalage horizontal pour toutes les lignes
                .attr("y", (d, i) => (i * (baseHeight + spaceBetweenLines)) + 150) // Décalage vertical pour chaque ligne
                .text(d => d)  // Afficher les bases pour cette ligne
                .attr("font-size", "16px")
                .attr("fill",(d,i) =>{
                    const basePosition = windowStart + i;
                    console.log(basePosition);
                    console.log(selectedGeneData.some(gene => gene.start <= basePosition && gene.end >= basePosition))
                    return selectedGeneData.some(gene => gene.start <= basePosition && gene.end >= basePosition)
                    ? "blue" : "black";
                })
                .on("mouseover", (event, d) => {
                    tooltip.style.display = "block";
                    tooltip.innerHTML = `Bases: ${d}`;
                    tooltip.style.left = (event.pageX + 10) + "px";
                    tooltip.style.top = (event.pageY + 10) + "px";
                })
                .on("mouseout", () => {
                    tooltip.style.display = "none";
                });
        
        }
        
    }

    zoomSlider.addEventListener("input", function () {
        windowInput.value = windowStart; // Synchronise l'input avec le slider
        zoomLevel = +zoomSlider.value;
        visibleRange = maxChromosomeSize / zoomLevel;
        windowSlider.max = maxChromosomeSize - visibleRange;
        document.getElementById("zoom-value").textContent = `Zoom: ${zoomLevel}x`;
        xScale.domain([windowStart, windowStart + visibleRange]);
        fetchSequence();
        updateXAxis();
    });

    windowSlider.addEventListener("input", function () {
        windowStart = +windowSlider.value;
        xScale.domain([windowStart, windowStart + visibleRange]);
        windowInput.value = windowStart;
        fetchSequence();
        updateXAxis();

    });


    // Dessiner l'axe X
    function updateXAxis() {
        svg.select(".x-axis").remove(); // Supprimer l'axe précédent
        const xAxis = d3.axisBottom(xScale).ticks(10);
        svg.append("g")
            .attr("class", "x-axis")
            .attr("transform", `translate(0, 100)`)
            .call(xAxis);
    }


    document.getElementById("zoom-value").textContent = `Zoom: ${zoomLevel}x`;
    document.getElementById("window-range").max = maxChromosomeSize - visibleRange;
    document.getElementById("window-range").value = windowStart;
    document.getElementById("window-input").value = windowStart;
    document.getElementById("zoom-range").value = zoomLevel;

        

});
