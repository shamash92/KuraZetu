export interface ICountyFeature {
    id: number;
    type: "Feature";
    geometry: {
        type: "Polygon";
        coordinates: [number, number][][];
    };
    properties: {
        number: number;
        name: string;
    };
}

export type TLevelTabs =
    "president" | "governor" | "senator" | "womanRep" | "mp" | "mca";

type TLevelDjango =
    "president" | "governor" | "senator" | "mp" | "women_rep" | "mca";

interface ICandidateDetails {
    id: number;
    first_name: string;
    last_name: string;
    surname: null | string;
    party: string;
    party_color: string;
    level: TLevelDjango;
    passport_photo: null | string;
    county: null;
    constituency: null;
    ward: null;
    is_verified: boolean;
    verified_by_party: boolean;
}

export interface IPollingStationResult {
    candidate: ICandidateDetails;
    votes: number;
}

export default {};
