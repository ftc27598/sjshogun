import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowDown, ArrowDownToLine, ArrowUpRight, ChevronDown, Flower2, RefreshCw, Sun } from "lucide-react";
import Navigation from "@/components/Navigation";
import PollinateModel from "@/components/pollinate/PollinateModel";
import "./ProjectPollinate.css";

const folder = "/project-pollinate/";
const downloads = 617;
const files = [
  { name: "Housing", detail: "Print with the back on the bed", format: "STL", file: "housing.stl" },
  { name: "Removable roof", detail: "Print with the front gable on the bed", format: "STL", file: "roof.stl" },
  { name: "Editable design", detail: "Assembly and individual parts", format: "SCAD", file: "bee-hotel.scad" },
  { name: "Blueprints", detail: "Dimensions and assembly details", format: "SVG", file: "blueprints.svg" },
];

function ImpactEstimate() {
  const [buildRate, setBuildRate] = useState(25);
  const hotels = Math.floor(downloads * buildRate / 100);
  const format = (value: number) => value.toLocaleString("en-US");

  return (
    <section className="pp-impact pp-width" aria-labelledby="pp-impact-title">
      <h2 id="pp-impact-title">Potential impact</h2>
      <div className="pp-impact-numbers" aria-live="polite" aria-atomic="true">
        <div><strong>{format(hotels)}</strong><span>Possible bee hotels</span></div>
        <div><strong>{format(hotels * 48)}</strong><span>Potential nesting spaces</span></div>
      </div>
      <div className="pp-assumptions">
        <div>
          <label htmlFor="pp-build-rate">If <strong>{buildRate}%</strong> of downloads become builds</label>
          <input id="pp-build-rate" type="range" min="5" max="100" step="5" value={buildRate} onChange={event => setBuildRate(Number(event.target.value))} aria-valuetext={buildRate + " percent of downloads become builds"} />
          <div className="pp-range-labels"><span>5%</span><span>100%</span></div>
        </div>
        <p>The estimate assumes one hotel per build and 48 natural nesting tubes per hotel. Actual builds and occupancy are unknown.</p>
      </div>
    </section>
  );
}

export default function ProjectPollinate() {
  const heroRef = useRef<HTMLElement>(null);
  const [frontView, setFrontView] = useState(false);

  useEffect(() => {
    const previousTitle = document.title;
    const description = document.querySelector('meta[name="description"]');
    const previousDescription = description?.getAttribute("content");
    document.title = "Project Pollinate — A bee hotel by SJ Shogun";
    description?.setAttribute("content", "Print a bee hotel with Project Pollinate. Free STL parts, editable CAD, blueprints, and assembly notes from SJ Shogun.");
    return () => {
      document.title = previousTitle;
      if (previousDescription != null) description?.setAttribute("content", previousDescription);
    };
  }, []);

  return (
    <div className="pollinate-page">
      <a href="#pollinate-main" className="skip-link">Skip to main content</a>
      <Navigation />
      <main id="pollinate-main">
        <section className="pp-hero pp-width" ref={heroRef} aria-labelledby="pp-title">
          <div className="pp-hero-heading">
            <h1 id="pp-title">Project <span>Pollinate</span></h1>
            <p className="pp-hero-subtitle">An open-source bee hotel from SJ Shogun. Print the housing and add natural reeds for solitary bees.</p>
            <a href="#downloads" className="pp-download-button">Get the free files <ArrowDown size={16} /></a>
            <dl className="pp-hero-stats">
              <div><dt>Page views</dt><dd>19,351</dd></div>
              <div><dt>Downloads</dt><dd>{downloads}</dd></div>
            </dl>
          </div>
          <figure className="pp-viewer">
            <div className="pp-product-stage">
              <PollinateModel frontView={frontView} sectionRef={heroRef} />
            </div>
            <figcaption className="pp-viewer-footer">
              <div className="pp-view-switch" role="group" aria-label="Product view">
                <button type="button" aria-pressed={!frontView} onClick={() => setFrontView(false)}>Explore</button>
                <button type="button" aria-pressed={frontView} onClick={() => setFrontView(true)}>Front view</button>
              </div>
              <span className="pp-render-caption">Shown with natural reeds</span>
            </figcaption>
          </figure>
        </section>

        <section className="pp-download-section pp-width" id="downloads" aria-labelledby="pp-files-title">
          <div className="pp-files-heading">
            <div>
              <h2 id="pp-files-title">Download the files</h2>
              <p>Version 1.1 includes STL parts, editable CAD, blueprints, and build notes.</p>
            </div>
            <a href={folder + "project-pollinate-v1.zip"} download className="pp-download-button">Download ZIP <ArrowDownToLine size={16} /></a>
          </div>
          <div className="pp-file-grid">
            {files.map(file => (
              <a href={folder + file.file} download key={file.file} className="pp-file">
                <span className="pp-file-format">{file.format}</span>
                <span className="pp-file-description"><strong>{file.name}</strong><span>{file.detail}</span></span>
                <ArrowDownToLine size={17} />
              </a>
            ))}
          </div>
          <details className="pp-print-notes">
            <summary>Before you print <ChevronDown size={15} /></summary>
            <div>
              <p><strong>Printer.</strong> Use a 220 × 220 × 250 mm build volume or larger. Print the roof on its front gable. Use a 5 mm brim and set skirt loops to zero so it fits on a 220 mm bed.</p>
              <p><strong>Assembly.</strong> Use the v1.1 roof and housing as a pair. Lower the roof onto the housing and secure it with four M3 × 16 mm bolts, washers, and nuts.</p>
              <p><strong>Fit.</strong> Both parts sliced at 0.2 mm without supports. Assembly clearance and bolt alignment passed in CAD. Physical printing and fit testing are pending.</p>
              <a href={folder + "README.txt"} download>Read the full build notes <ArrowDownToLine size={13} /></a>
              <a href={folder + "validation.json"} download>Mesh validation report <ArrowDownToLine size={13} /></a>
            </div>
          </details>
        </section>

        <ImpactEstimate />

        <section className="pp-design pp-width" id="design" aria-labelledby="pp-design-title">
          <div className="pp-section-top">
            <h2 id="pp-design-title">Design and dimensions</h2>
            <a href={folder + "blueprints.svg"} download className="pp-inline-link">Download blueprints <ArrowDownToLine size={15} /></a>
          </div>
          <a href={folder + "blueprints.svg"} target="_blank" rel="noopener noreferrer" className="pp-engineering pp-blueprint-link">
            <img src={folder + "blueprints-dark.svg"} alt="Project Pollinate v1.1 front and right-side blueprints showing the gables, 50 mm front overhang, flush rear edge, bolt locations, and print orientations" width="1200" height="820" loading="lazy" />
            <div className="pp-engineering-note"><span>Dimensions in mm</span><span>Open full drawing <ArrowUpRight size={12} /></span></div>
          </a>
          <div className="pp-features">
            <article><h3>Closed gables</h3><p>A front baffle and a raised rear wall fill the gaps under the roof. The reed entrance stays open, and the roof lifts off for maintenance.</p></article>
            <article><h3>Mounting and drainage</h3><p>Two holes in the back secure the housing. Two holes in the floor let water drain.</p></article>
            <article><h3>Natural reeds</h3><p>Use reeds with closed backs and smooth entrances. Choose sizes suited to the solitary bees in your area.</p></article>
          </div>
        </section>

        <section className="pp-habitat" aria-labelledby="pp-habitat-title">
          <div className="pp-width">
            <h2 id="pp-habitat-title">Placement and care</h2>
            <div className="pp-care-grid">
              <article><Sun /><h3>Mount it under cover</h3><p>Mount the hotel securely under cover where it gets morning sun.</p></article>
              <article><Flower2 /><h3>Plant native flowers</h3><p>Choose nearby flowers that provide pollen and nectar at different times of year.</p></article>
              <article><RefreshCw /><h3>Replace nesting materials</h3><p>Inspect the hotel regularly and follow local guidance for seasonal care.</p></article>
            </div>
            <a className="pp-source-link" href="https://extension.usu.edu/planthealth/research/making-and-managing-wild-bee-hotels" target="_blank" rel="noopener noreferrer">Bee hotel care guide · Utah State University <ArrowUpRight size={13} /></a>
          </div>
        </section>
      </main>
      <footer className="pp-footer pp-width">
        <div>
          <Link to="/project-pollinate">Project Pollinate</Link>
          <p>By Saint John’s Shogun · Free under <a href="https://creativecommons.org/licenses/by/4.0/" target="_blank" rel="noopener noreferrer">CC BY 4.0</a></p>
        </div>
        <Link to="/">Back to Shogun <ArrowUpRight size={15} /></Link>
      </footer>
    </div>
  );
}
