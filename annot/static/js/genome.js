document.addEventListener("DOMContentLoaded", function () {
    const selectChrom = document.getElementById('select_myK');
    const zoomSlider = document.getElementById("zoom-range");
    const windowSlider = document.getElementById("window-range");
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
        svg.selectAll(".base")
            .data(chromsequence.split(''))
            .enter()
            .append("text")
            .attr("class", "base")
            .attr("x", (d, i) => xScale(i + windowStart))
            .attr("y", 120)
            .text(d => d)
            .attr("fill", d => selectedGeneData.some(g => g[1] <= windowStart + d && g[2] >= windowStart + d) ? "red" : "black");
        console.log(windowStart,windowStart+visibleRange);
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
                    
            })
            .on("mousemove", event => {
                tooltip.style.left = (event.pageX + 10) + "px";
                tooltip.style.top = (event.pageY + 10) + "px";
            })
            .on("mouseout", () => {
                tooltip.style.display = "none";
            })
            .on("click", (event,d) => {
                const url = `/gene_protein/${d.id}`;
                window.open(url);
            });
        
    }

    zoomSlider.addEventListener("input", function () {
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
        fetchSequence();
        updateXAxis();

    });

    // Dessiner l'axe X
    function updateXAxis() {
        svg.select(".x-axis").remove(); // Supprimer l'axe précédent
        const xAxis = d3.axisBottom(xScale).ticks(10);
        svg.append("g")
            .attr("class", "x-axis")
            .attr("transform", `translate(0, ${height - 50})`)
            .call(xAxis);
    }


    document.getElementById("zoom-value").textContent = `Zoom: ${zoomLevel}x`;
    document.getElementById("window-range").max = maxChromosomeSize - visibleRange;
    document.getElementById("window-range").value = windowStart;
    document.getElementById("zoom-range").value = zoomLevel;
        

});
