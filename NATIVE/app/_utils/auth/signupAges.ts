const minimumAge = 18;
const maximumAge = 80;

export const signupAges = Array.from(
    {length: maximumAge - minimumAge + 1},
    (_, index) => String(minimumAge + index),
);
