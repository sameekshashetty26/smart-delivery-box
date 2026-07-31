#include <Servo.h>
Servo servo1;
Servo servo2;
void setup() {
servo1.attach(9);
servo2.attach(10);
servo1.write(90);//neutral position
servo2.write(90);
}
void loop() {
  for(int pos=90;pos<=180;pos+=1){
    servo1.write(pos);
    delay(15);
  }
  for(int pos=180;pos>=90;pos-=1){
    servo1.write(pos);
    delay(15);
  }
  for(int pos=0;pos<=90;pos+=1){
    servo1.write(pos);
    delay(15);}
  delay(1000);
  for(int pos=90;pos<=180;pos+=1){
    servo2.write(pos);
    delay(15);
  }
  for(int pos=180;pos>=90;pos-=1){
    servo2.write(pos);
    delay(15);
  }
  for(int pos=0;pos<=90;pos+=1){
    servo2.write(pos);
    delay(15);}
delay(1000);

}
