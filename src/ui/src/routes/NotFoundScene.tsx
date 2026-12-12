export function NotFoundScene() {
    return (
        <svg className="not-found-scene" xmlns="http://www.w3.org/2000/svg" viewBox="0 -10 900 390" aria-hidden="true" fill="#11110f" stroke="#11110f" strokeLinejoin="round" strokeLinecap="round" strokeWidth="4">
            <defs>
                <path id="nf-four" fillRule="evenodd" d="M215 73H300V224H329V282H300V327H227V282H82V229ZM227 151 164 224H227Z" />
                <pattern id="nf-dots" patternUnits="userSpaceOnUse" width="6" height="6">
                    <circle cx="2" cy="2" r="1.15" stroke="none" />
                </pattern>
                <path id="nf-spark" d="M0-21Q2-3 16 0Q2 2 0 21Q-2 2-16 0Q-2-3 0-21" strokeWidth="2" />
                <g id="nf-arm">
                    <path d="M381 233Q330 297 308 188" strokeWidth="13" fill="none" />
                    <g transform="translate(308 190) rotate(-20)" fill="#fffef8">
                        <path d="M-12-2C-28-8-42-25-36-32Q-31-38-20-28C-36-53-23-60-12-45L-4-32C-9-63 6-64 9-43L12-26C26-44 37-32 23-18L12-2Z" />
                        <path d="M-15-7Q0-12 15-7Q21-4 15 4Q0 9-15 4Q-21 0-15-7Z" />
                        <path d="M12-26Q-1-25-3-17" fill="none" strokeWidth="3" />
                    </g>
                </g>
                <g id="nf-leg">
                    <path d="M411 282Q415 312 397 333" strokeWidth="16" fill="none" />
                    <path d="M377 318Q389 306 411 323L406 350Q381 360 345 349C339 330 354 315 377 318Z" fill="#fffef8" />
                    <path d="M344 343Q363 349 407 342L408 354Q362 362 341 352Z" fill="#c4ff5e" />
                    <path d="M374 318L368 326M385 319 379 328" fill="none" />
                </g>
            </defs>
            <g stroke="none">
                <ellipse cx="450" cy="355" rx="141" ry="10" />
                <ellipse cx="179" cy="351" rx="112" ry="5" opacity=".13" />
                <ellipse cx="721" cy="351" rx="112" ry="5" opacity=".13" />
            </g>
            <use href="#nf-four" transform="translate(-26 0) rotate(-5 210 200)" />
            <use href="#nf-four" transform="translate(516 0) rotate(5 210 200)" />
            <use href="#nf-spark" transform="translate(116 108) scale(.55)" />
            <use href="#nf-spark" transform="translate(843 174) scale(.45)" />
            <use href="#nf-leg" />
            <use href="#nf-leg" transform="translate(900 0) scale(-1 1)" />
            <use href="#nf-arm" />
            <use href="#nf-arm" transform="translate(900 0) scale(-1 1)" />
            <g transform="rotate(-5 450 217)" strokeWidth="5">
                <path d="M361 156H544L538 282Q538 294 526 294H379Q367 294 367 282Z" fill="#c4ff5e" />
                <path d="M364 167H541V189H366M515 185H540L536 282Q536 292 525 292H515Z" stroke="none" fill="url(#nf-dots)" />
                <path d="M354 147 377 118H522L548 147V174H354Z" fill="#c4ff5e" />
                <path d="M354 147H548M396 134H505" strokeWidth="6" />
                <g className="not-found-ballot">
                    <g transform="translate(0 -14) rotate(15 450 84)">
                        <path d="M408 28H477L496 48V111H408Z" fill="#fffef8" />
                        <path d="M477 28V48H496" fill="#c4ff5e" />
                        <path d="M430 69 446 85 473 55" fill="none" strokeWidth="11" />
                    </g>
                </g>
                <path d="M419 198q-10 0-16 8m64-8q10 0 16 8" fill="none" />
                <g fill="#fffef8" strokeWidth="4">
                    <ellipse cx="425" cy="230" rx="19" ry="25" />
                    <ellipse cx="463" cy="230" rx="19" ry="25" />
                </g>
                <g className="not-found-eyes" stroke="none">
                    <ellipse cx="432" cy="227" rx="8" ry="14" />
                    <ellipse cx="470" cy="227" rx="8" ry="14" />
                    <circle cx="435" cy="221" r="3" fill="white" />
                    <circle cx="473" cy="221" r="3" fill="white" />
                </g>
                <path d="M433 272q10-12 22-4" fill="none" />
                <path d="M390 248h8m92 0h8" stroke="#fa7240" strokeWidth="9" />
            </g>
            <g transform="translate(555 61) rotate(17)" strokeWidth="4" fill="#ff794e">
                <path d="M-26-10C-26-44 28-44 28-12C28 9 10 7 10 20H-8C-8-3 8 1 8-12C8-21-7-21-7-10Z" />
                <circle cy="34" cx="1" r="9" />
            </g>
            <path d="M360 57l-13-11m31 3-4-15" strokeWidth="4" />
        </svg>
    );
}
