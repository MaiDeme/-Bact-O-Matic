// genomeVisualization.js
const svg = d3.select("svg");
const width = +svg.attr("width");
const height = +svg.attr("height");

const data = [
    { id: "Gene1", start: 10, end: 100, info: "Gene 1 Info" },
    { id: "Gene2", start: 150, end: 250, info: "Gene 2 Info" },
    { id: "Gene3", start: 300, end: 400, info: "Gene 3 Info" },
];

const xScale = d3.scaleLinear()
    .domain([0, 500]) // Assume the genome spans 0 to 500 for this example
    .range([0, width]);

const tooltip = d3.select("#tooltip");

svg.selectAll("rect")
    .data(data)
    .enter()
    .append("rect")
    .attr("class", "gene")
    .attr("x", d => xScale(d.start))
    .attr("y", 50)
    .attr("width", d => xScale(d.end - d.start))
    .attr("height", 30)
    .on("mouseover", (event, d) => {
        tooltip.style("display", "block")
            .html(`<strong>${d.id}</strong><br>${d.info}`)
            .style("left", (event.pageX + 10) + "px")
            .style("top", (event.pageY + 10) + "px");
    })
    .on("mousemove", (event) => {
        tooltip.style("left", (event.pageX + 10) + "px")
            .style("top", (event.pageY + 10) + "px");
    })
    .on("mouseout", () => {
        tooltip.style("display", "none");
    });

const xAxis = d3.axisBottom(xScale).ticks(10);
svg.append("g")
    .attr("transform", `translate(0, ${height - 50})`)
    .call(xAxis);
