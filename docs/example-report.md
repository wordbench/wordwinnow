# An example report

Every output below was printed by Wordwinnow 2.5.0.

The file holds the output, unedited, of the README's third command, then that
of `wordwinnow show` with `--detail` for the same analysis.

Both list the same first words of the FOCUS tier, as their last lines say, so
the analysis holds more than the file shows.

Both were written by `make example-report` from the release's wheel, in a new
home after `wordwinnow setup`, at 80 columns, with nothing changed but the
spaces at the ends of lines.

The meanings are WordNet's, and the dictionary was not asked, as the command's
`--no-dictionary` says.

The id names an analysis stored in the new home the commands ran in, which was
removed afterwards, so `wordwinnow show` finds it nowhere.

The animation
[demo.gif](https://github.com/wordbench/wordwinnow/blob/v2.5.0/docs/images/demo.gif)
shows the first three rows and the first two cards of the same list, for the
same story and learner, with the story read from a file.

The sources' terms are in
[NOTICE](https://github.com/wordbench/wordwinnow/blob/v2.5.0/NOTICE) and
[data/reference/ATTRIBUTION.md](https://github.com/wordbench/wordwinnow/blob/v2.5.0/data/reference/ATTRIBUTION.md).

```sh
curl -sSfL https://raw.githubusercontent.com/wordbench/wordwinnow/v2.5.0/data/corpus/a-scandal-in-bohemia.txt | wordwinnow analyze - --level A2 --target B1 --no-dictionary
```

```text
Text     read from standard input, beginning “A Scandal in Bohemia To Sherlock
         Holmes she is”
Learner  A2, working toward B1, no known words
Found    1,144 words to study: 658 FOCUS, 486 STRETCH; 364 REVIEW, below A2

FOCUS, from A2 to B1: study these first

 photograph  noun       A2   ×21  a representation of a person or scene in the
                                  form of a print or transparent slide; recorded
                                  by a camera on light-sensitive material
 call        verb       A2   ×12  assign a specified (usually proper) proper
                                  name to
 indeed      adverb     A2   ×11  in truth (often tends to intensify)
 follow      verb       A2   ×10  to travel behind, go after, come after
 cry         verb       A2   ×10  utter a sudden loud cry
 rush        verb       B1   ×10  move fast
 still       adverb     A2    ×9  with reference to action or condition; without
                                  change, interruption, or cessation
 part        noun       A2    ×9  something determined in relation to something
                                  that includes it
 throw       verb       A2    ×9  propel through the air
 gentleman   noun       B1    ×9  a man of refinement
 front       noun       A2    ×8  the side that is forward or prominent
 drive       verb       A2    ×8  operate or control a vehicle
 remark      verb       B1    ×8  make mention of
 rather      adverb     A2    ×7  on the contrary
 wish        verb       A2    ×7  hope for; have a wish
 observe     verb       B1    ×7  discover or determine the existence, presence,
                                  or fact of
 understand  verb       A2    ×6  know and comprehend the nature or meaning of
 quite       adverb     A2    ×6  to a degree (not used with a negative)
 clear       adjective  A2    ×6  readily apparent to the mind
 return      verb       A2    ×6  go or come back to place, condition, or
                                  activity where one has been before
 step        noun       A2    ×6  any maneuver made as part of progress toward a
                                  goal
 none        noun       A2*   ×6  a canonical hour that is the ninth hour of the
                                  day counting from sunrise
 doubt       noun       A2    ×6  the state of being unsure of something
 raise       verb       A2    ×6  raise the level or amount of something
 holmes      noun       B1*   ×6  a fictitious detective in stories by A. Conan
                                  Doyle
 even        adverb     A2    ×5  used as an intensive especially to indicate
                                  something unexpected
 however     adverb     A2    ×5  despite anything to the contrary (usually
                                  following a concession)
 enough      adverb     A2    ×5  as much as necessary; (`plenty' is
                                  nonstandard)
 light       verb       B1    ×5  make lighter or brighter
 stand       verb       A2    ×5  be standing; be upright
 send        verb       A2    ×5  cause to go somewhere
 lose        verb       A2    ×5  fail to keep or to maintain; cease to have,
                                  either physically or in an abstract sense
 seem        verb       A2    ×5  give a certain impression or have a certain
                                  outward aspect
 german      adjective  B1*   ×5  of or pertaining to or characteristic of
                                  Germany or its people or language
 reach       verb       A2    ×5  reach a destination, either real or abstract
 appear      verb       A2    ×5  give a certain impression or have a certain
                                  outward aspect
 twice       adverb     A2    ×5  two times
 soul        noun       B1    ×5  the immaterial part of a person; the actuating
                                  cause of an individual life
 marry       verb       A2    ×5  take in marriage
 visitor     noun       A2    ×5  someone who visits

×n is how often the text uses the word; each level is the word's CEFR level.
* estimated by the level model; the other levels are from reference lists.
Meanings are WordNet's, one for each word, which may not be the one the text
uses; --detail lists the others, and the dictionary was not asked.

Showing 40 of 658 FOCUS words; --rows raises the limit, and --tier stretch shows
the next tier.
wordwinnow show 7911acb8-c112-400b-80a7-e6484dfb1f4f shows this again.
```

The cards below are from the same analysis, shown with `--detail`.

```sh
wordwinnow show 7911acb8-c112-400b-80a7-e6484dfb1f4f --detail
```

```text
Text     read from standard input, beginning “A Scandal in Bohemia To Sherlock
         Holmes she is”
Learner  A2, working toward B1, no known words
Found    1,144 words to study: 658 FOCUS, 486 STRETCH; 364 REVIEW, below A2

focus  photograph  noun  A2 (reference list)  ×21
  in the text   “My photograph.”
  dictionary    not asked about this word
  WordNet       1  a representation of a person or scene in the form of a print
                   or transparent slide; recorded by a camera on light-sensitive
                   material  same as photo, exposure, picture

focus  call  verb  A2 (reference list)  ×12
  in the text   “There will call upon you tonight, at a quarter to eight
                o’clock,” it said, “a gentleman who desires to consult you upon
                a matter of the very deepest moment.
  dictionary    not asked about this word
  WordNet       1  assign a specified (usually proper) proper name to  same as
                   name
                2  ascribe a quality to or give a name of a common noun that
                   reflects a quality
                   He called me a bastard
                3  get or try to get into communication (with someone) by
                   telephone  same as telephone, call up, phone
                   I tried to call you all night

focus  indeed  adverb  A2 (reference list)  ×11
  in the text   “Indeed, I should have thought a little more.
  dictionary    not asked about this word
  WordNet       1  in truth (often tends to intensify)  same as so
                   they said the car would break down and indeed it did
                2  (used as an interjection) an expression of surprise or
                   skepticism or irony etc.
                   Wants to marry the butler? Indeed!

focus  follow  verb  A2 (reference list)  ×10
  in the text   He was still, as ever, deeply attracted by the study of crime,
                and occupied his immense faculties and extraordinary powers of
                observation in following out those clues, and clearing up those
                mysteries which had been abandoned as hopeless by the official
                police.
  dictionary    not asked about this word
  WordNet       1  to travel behind, go after, come after  opposite of precede
                   The ducklings followed their mother around the pond
                2  be later in time  same as postdate
                   Tuesday always follows Monday
                3  come as a logical consequence; follow logically  same as fall
                   out
                   It follows that your assertion is false

focus  cry  verb  A2 (reference list)  ×10
  in the text   “You are right,” he cried; “I am the King.
  dictionary    not asked about this word
  WordNet       1  utter a sudden loud cry  same as shout, shout out, call
                   she cried with pain when the doctor inserted the needle
                2  shed tears because of sadness, rage, or pain  same as weep;
                   opposite of laugh
                   She cried bitterly when she heard the news of his death
                3  utter aloud; often with surprise, horror, or joy  same as
                   exclaim, cry out, outcry
                   `Help!' she cried

focus  rush  verb  B1 (reference list)  ×10
  in the text   As it pulled up, one of the loafing men at the corner dashed
                forward to open the door in the hope of earning a copper, but
                was elbowed away by another loafer, who had rushed up with the
                same intention.
  dictionary    not asked about this word
  WordNet       1  move fast  same as hotfoot, hasten, hie; opposite of linger
                   He rushed down the hall to receive his guests
                2  attack suddenly
                3  urge to an unnatural speed  same as hurry; opposite of delay
                   Don't rush me, please!

focus  still  adverb  A2 (reference list)  ×9
  in the text   He was still, as ever, deeply attracted by the study of crime,
                and occupied his immense faculties and extraordinary powers of
                observation in following out those clues, and clearing up those
                mysteries which had been abandoned as hopeless by the official
                police.
  dictionary    not asked about this word
  WordNet       1  with reference to action or condition; without change,
                   interruption, or cessation  opposite of no longer
                   it's still warm outside
                2  despite anything to the contrary (usually following a
                   concession)  same as however, nevertheless, withal
                   granted that it is dangerous, all the same I still want to go
                3  to a greater degree or extent; used with comparisons  same as
                   even, yet
                   an even (or still) more interesting problem

focus  part  noun  A2 (reference list)  ×9
  in the text   I rang the bell and was shown up to the chamber which had
                formerly been in part my own.
  dictionary    not asked about this word
  WordNet       1  something determined in relation to something that includes
                   it  same as portion, component part, component
                   he wanted to feel a part of something bigger than himself
                2  something less than the whole of a human artifact  same as
                   portion
                   the rear part of the house
                3  a portion of a natural object  same as piece

focus  throw  verb  A2 (reference list)  ×9
  in the text   But for the trained reasoner to admit such intrusions into his
                own delicate and finely adjusted temperament was to introduce a
                distracting factor which might throw a doubt upon all his mental
                results.
  dictionary    not asked about this word
  WordNet       1  propel through the air
                   throw a frisbee
                2  move violently, energetically, or carelessly
                   She threw herself forwards
                3  get rid of  same as shed, cast, cast off

focus  gentleman  noun  B1 (reference list)  ×9
  in the text   As to your practice, if a gentleman walks into my rooms smelling
                of iodoform, with a black mark of nitrate of silver upon his
                right forefinger, and a bulge on the right side of his top-hat
                to show where he has secreted his stethoscope, I must be dull,
                indeed, if I do not pronounce him to be an active member of the
                medical profession.”
  dictionary    not asked about this word
  WordNet       1  a man of refinement
                2  a manservant who acts as a personal attendant to his employer
                   same as valet, valet de chambre, gentleman's gentleman

focus  front  noun  A2 (reference list)  ×8
  in the text   Heavy bands of astrakhan were slashed across the sleeves and
                fronts of his double-breasted coat, while the deep blue cloak
                which was thrown over his shoulders was lined with
                flame-coloured silk and secured at the neck with a brooch which
                consisted of a single flaming beryl.
  dictionary    not asked about this word
  WordNet       1  the side that is forward or prominent  same as front end,
                   forepart; opposite of rear
                2  the line along which opposing armies face each other  same as
                   battlefront, front line
                3  the outward appearance of a person
                   he put up a bold front

focus  drive  verb  A2 (reference list)  ×8
  in the text   She lives quietly, sings at concerts, drives out at five every
                day, and returns at seven sharp for dinner.
  dictionary    not asked about this word
  WordNet       1  operate or control a vehicle
                   drive a car or bus
                2  travel or be transported in a vehicle  same as motor
                   We drove to the university every morning
                3  cause someone or something to move by driving
                   She drove me to school every day

focus  remark  verb  B1 (reference list)  ×8
  in the text   “Wedlock suits you,” he remarked.
  dictionary    not asked about this word
  WordNet       1  make mention of  same as note, observe, mention
                2  make or write a comment on  same as comment, notice, point
                   out

focus  rather  adverb  A2 (reference list)  ×7
  in the text   “The name of the maker, no doubt; or his monogram, rather.”
  dictionary    not asked about this word
  WordNet       1  on the contrary  same as instead
                   rather than disappoint the children, he did two quick tricks
                   before he left
                2  to some (great or small) extent  same as kind of, kinda, sort
                   of
                   it was rather cold
                3  more readily or willingly  same as preferably, sooner
                   I'd rather be in Philadelphia

focus  wish  verb  A2 (reference list)  ×7
  in the text   “The august person who employs me wishes his agent to be unknown
                to you, and I may confess at once that the title by which I have
                just called myself is not exactly my own.”
  dictionary    not asked about this word
  WordNet       1  hope for; have a wish
                   I wish I could go home now
                2  prefer or wish to do something  same as care, like
                3  make or express a wish
                   I wish that Christmas were over

focus  observe  verb  B1 (reference list)  ×7
  in the text   He was, I take it, the most perfect reasoning and observing
                machine that the world has seen, but as a lover he would have
                placed himself in a false position.
  dictionary    not asked about this word
  WordNet       1  discover or determine the existence, presence, or fact of
                   same as detect, find, discover
                2  make mention of  same as note, mention, remark
                   She observed that his presentation took up too much time
                3  observe with care or pay close attention to  same as note,
                   take note

focus  understand  verb  A2 (reference list)  ×6
  in the text   I understand that this gentleman, your friend, is a man of
                honour and discretion, whom I may trust with a matter of the
                most extreme importance.
  dictionary    not asked about this word
  WordNet       1  know and comprehend the nature or meaning of
                   She did not understand her husband
                2  perceive (an idea or situation) mentally  same as realize,
                   realise, see
                   I don't understand the idea
                3  make sense of a language  same as read, interpret, translate
                   She understands French

focus  quite  adverb  A2 (reference list)  ×6
  in the text   Living in London—quite so!
  dictionary    not asked about this word
  WordNet       1  to a degree (not used with a negative)  same as rather
                   quite tasty
                2  to the greatest extent; completely
                   you're quite right
                3  of an unusually noticeable or exceptional or remarkable kind
                   (not used with a negative)  same as quite a, quite an
                   her victory was quite something

focus  clear  adjective  A2 (reference list)  ×6
  in the text   The distinction is clear.
  dictionary    not asked about this word
  WordNet       1  readily apparent to the mind  opposite of unclear
                   a clear and present danger
                2  free from confusion or doubt
                   a complex problem requiring a clear head
                3  affording free passage or view  same as open
                   a clear view

focus  return  verb  A2 (reference list)  ×6
  in the text   One night—it was on the twentieth of March, 1888—I was returning
                from a journey to a patient (for I had now returned to civil
                practice), when my way led me through Baker Street.
  dictionary    not asked about this word
  WordNet       1  go or come back to place, condition, or activity where one
                   has been before
                   return to your native land
                2  give back  same as render
                3  go back to a previous state  same as revert, retrovert,
                   regress

focus  step  noun  A2 (reference list)  ×6
  in the text   For example, you have frequently seen the steps which lead up
                from the hall to this room.”
  dictionary    not asked about this word
  WordNet       1  any maneuver made as part of progress toward a goal  same as
                   measure
                2  the distance covered by a step  same as footstep, pace,
                   stride
                3  the act of changing location by raising the foot and setting
                   it down

focus  none  noun  A2 (model)  ×6
  in the text   “It is both, or none,” said he.
  dictionary    not asked about this word
  WordNet       1  a canonical hour that is the ninth hour of the day counting
                   from sunrise
                2  a service in the Roman Catholic Church formerly read or
                   chanted at 3 PM (the ninth hour counting from sunrise) but
                   now somewhat earlier

focus  doubt  noun  A2 (reference list)  ×6
  in the text   But for the trained reasoner to admit such intrusions into his
                own delicate and finely adjusted temperament was to introduce a
                distracting factor which might throw a doubt upon all his mental
                results.
  dictionary    not asked about this word
  WordNet       1  the state of being unsure of something  same as uncertainty,
                   incertitude, dubiety
                2  uncertainty about the truth or factuality or existence of
                   something  same as dubiousness, doubtfulness, question

focus  raise  verb  A2 (reference list)  ×6
  in the text   He carried a broad-brimmed hat in his hand, while he wore across
                the upper part of his face, extending down past the cheekbones,
                a black vizard mask, which he had apparently adjusted that very
                moment, for his hand was still raised to it as he entered.
  dictionary    not asked about this word
  WordNet       1  raise the level or amount of something
                   raise my salary
                2  raise from a lower to a higher position  same as lift,
                   elevate, get up; opposite of lower
                   Raise your hands
                3  cause to be heard or known; express or utter
                   raise a shout

focus  holmes  noun  B1 (model)  ×6
  in the text   asked Holmes.
  dictionary    not asked about this word
  WordNet       1  a fictitious detective in stories by A. Conan Doyle (a name)
                   same as Sherlock Holmes
                2  United States jurist noted for his liberal opinions
                   (1841-1935) (a name)  same as Oliver Wendell Holmes Jr.
                3  United States writer of humorous essays (1809-1894) (a name)
                   same as Oliver Wendell Holmes

focus  even  adverb  A2 (reference list)  ×5
  in the text   His rooms were brilliantly lit, and, even as I looked up, I saw
                his tall, spare figure pass twice in a dark silhouette against
                the blind.
  dictionary    not asked about this word
  WordNet       1  used as an intensive especially to indicate something
                   unexpected
                   even an idiot knows that
                2  in spite of; notwithstanding
                   even when he is sick, he works
                3  to a greater degree or extent; used with comparisons  same as
                   yet, still
                   looked sick and felt even worse

focus  however  adverb  A2 (reference list)  ×5
  in the text   Beyond these signs of his activity, however, which I merely
                shared with all the readers of the daily press, I knew little of
                my former friend and companion.
  dictionary    not asked about this word
  WordNet       1  despite anything to the contrary (usually following a
                   concession)  same as nevertheless, withal, still
                   although I'm a little afraid, however I'd like to try it
                2  by contrast; on the other hand
                   the first part was easy; the second, however, took hours
                3  to whatever degree or extent
                   The results, however general, are important

focus  enough  adverb  A2 (reference list)  ×5
  in the text   By the way, since you are interested in these little problems,
                and since you are good enough to chronicle one or two of my
                trifling experiences, you may be interested in this.”
  dictionary    not asked about this word
  WordNet       1  as much as necessary; (`plenty' is nonstandard)  same as
                   plenty
                   Have I eaten enough?

focus  light  verb  B1 (reference list)  ×5
  in the text   His rooms were brilliantly lit, and, even as I looked up, I saw
                his tall, spare figure pass twice in a dark silhouette against
                the blind.
  dictionary    not asked about this word
  WordNet       1  make lighter or brighter  same as illume, illumine, light up
                2  begin to smoke  same as light up, fire up
                   After the meal, some of the diners lit up
                3  to come to rest, settle  same as alight, perch
                   Misfortune lighted upon him

focus  stand  verb  A2 (reference list)  ×5
  in the text   Then he stood before the fire and looked me over in his singular
                introspective fashion.
  dictionary    not asked about this word
  WordNet       1  be standing; be upright  same as stand up; opposite of sit,
                   lie
                   We had to stand for the entire performance!
                2  be in some specified state or condition
                   I stand corrected
                3  occupy a place or location, also metaphorically
                   We stand on common ground

focus  send  verb  A2 (reference list)  ×5
  in the text   His eyes sparkled, and he sent up a great blue triumphant cloud
                from his cigarette.
  dictionary    not asked about this word
  WordNet       1  cause to go somewhere  same as direct
                   The explosion sent the car flying in the air
                2  to cause or order to be taken, directed, or transmitted to
                   another place  same as send out
                   He had sent the dispatches downtown to the proper people and
                   had slept
                3  cause to be directed or transmitted to another place  same as
                   mail, post
                   send me your latest results

focus  lose  verb  A2 (reference list)  ×5
  in the text   I am lost without my Boswell.
  dictionary    not asked about this word
  WordNet       1  fail to keep or to maintain; cease to have, either physically
                   or in an abstract sense  opposite of keep
                   She lost her purse when she left it unattended on her seat
                2  fail to win  opposite of win
                   We lost the battle but we won the war
                3  suffer the loss of a person through death or removal
                   She lost her husband in the war

focus  seem  verb  A2 (reference list)  ×5
  in the text   There was not a soul there save the two whom I had followed and
                a surpliced clergyman, who seemed to be expostulating with them.
  dictionary    not asked about this word
  WordNet       1  give a certain impression or have a certain outward aspect
                   same as look, appear
                   She seems to be sleeping
                2  seem to be true, probable, or apparent  same as appear
                   It seems that he is very gifted
                3  appear to exist
                   There seems no reason to go ahead with the project now

focus  german  adjective  B1 (model)  ×5
  in the text   The G with the small t stands for ‘Gesellschaft,’ which is the
                German for ‘Company.’
  dictionary    not asked about this word
  WordNet       1  of or pertaining to or characteristic of Germany or its
                   people or language
                   German philosophers

focus  reach  verb  A2 (reference list)  ×5
  in the text   Behind there was nothing remarkable, save that the passage
                window could be reached from the top of the coach-house.
  dictionary    not asked about this word
  WordNet       1  reach a destination, either real or abstract  same as make,
                   attain, hit
                   The water reached the doorstep
                2  reach a point in time, or a certain state or level  same as
                   hit, attain
                   This car can reach a speed of 140 miles per hour
                3  move forward or upward in order to touch; also in a
                   metaphorical sense  same as reach out
                   Government reaches out to the people

focus  appear  verb  A2 (reference list)  ×5
  in the text   “When I hear you give your reasons,” I remarked, “the thing
                always appears to me to be so ridiculously simple that I could
                easily do it myself, though at each successive instance of your
                reasoning I am baffled until you explain your process.
  dictionary    not asked about this word
  WordNet       1  give a certain impression or have a certain outward aspect
                   same as look, seem
                   This appears to be a very difficult problem
                2  come into sight or view  opposite of disappear
                   He suddenly appeared at the wedding
                3  be issued or published  same as come out
                   Did your latest book appear yet?

focus  twice  adverb  A2 (reference list)  ×5
  in the text   Twice burglars in my pay ransacked her house.
  dictionary    not asked about this word
  WordNet       1  two times
                   I called her twice
                2  to double the degree  same as doubly, double

focus  soul  noun  B1 (reference list)  ×5
  in the text   My own complete happiness, and the home-centred interests which
                rise up around the man who first finds himself master of his own
                establishment, were sufficient to absorb all my attention, while
                Holmes, who loathed every form of society with his whole
                Bohemian soul, remained in our lodgings in Baker Street, buried
                among his old books, and alternating from week to week between
                cocaine and ambition, the drowsiness of the drug, and the fierce
                energy of his own keen nature.
  dictionary    not asked about this word
  WordNet       1  the immaterial part of a person; the actuating cause of an
                   individual life  same as psyche
                2  a human being  same as person, individual, someone
                3  deep feeling or emotion  same as soulfulness

focus  marry  verb  A2 (reference list)  ×5
  in the text   “I am about to be married.”
  dictionary    not asked about this word
  WordNet       1  take in marriage  same as get married, wed, conjoin
                2  perform a marriage ceremony  same as wed, tie, splice
                   The minister married us on Saturday

focus  visitor  noun  A2 (reference list)  ×5
  in the text   Be in your chamber then at that hour, and do not take it amiss
                if your visitor wear a mask.”
  dictionary    not asked about this word
  WordNet       1  someone who visits  same as visitant

Each card lists some meanings of its word: those this analysis kept, up to three
from each source. Its sentence is the first in the text that uses the word.
Which meaning the text uses there is not marked; that is yours to judge.

Showing 40 of 658 FOCUS words; --rows raises the limit, and --tier stretch shows
the next tier.
wordwinnow show 7911acb8-c112-400b-80a7-e6484dfb1f4f shows this again.
```
